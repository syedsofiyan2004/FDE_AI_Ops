import uuid
from dataclasses import dataclass
from typing import Literal

from opentelemetry import trace
from opentelemetry.trace import TracerProvider
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core import semconv
from app.core.errors import AppError, PromptNotConfiguredError
from app.core.telemetry import mark_span_error
from app.modules.prompts.models import Prompt, PromptVersion, PromptVersionStatus


@dataclass(frozen=True, slots=True)
class ResolvedPrompt:
    prompt_id: uuid.UUID
    key: str
    version_id: uuid.UUID
    version: int
    system_prompt: str
    knowledge_base_id: uuid.UUID | None = None
    knowledge_strategy: Literal["full_context", "retrieval"] | None = None


class PromptVersionNotFoundError(AppError):
    status_code = 404
    code = "prompt_version_not_found"
    public_message = "That prompt version does not exist."


class PromptResolver:
    """Reads an immutable snapshot of the active or explicitly selected prompt version."""

    def __init__(
        self,
        session_factory: async_sessionmaker[AsyncSession],
        *,
        tracer_provider: TracerProvider | None = None,
    ) -> None:
        self._session_factory = session_factory
        self._tracer = trace.get_tracer("aiops_hub.prompts", tracer_provider=tracer_provider)

    async def resolve_active(self, key: str) -> ResolvedPrompt:
        return await self._resolve(key, None)

    async def resolve_version(self, key: str, version: int) -> ResolvedPrompt:
        return await self._resolve(key, version)

    async def _resolve(self, key: str, version: int | None) -> ResolvedPrompt:
        span_name = (
            semconv.RESOLVE_ACTIVE_PROMPT_SPAN
            if version is None
            else semconv.RESOLVE_SELECTED_PROMPT_SPAN
        )
        with self._tracer.start_as_current_span(
            span_name,
            attributes={semconv.AIOPS_PROMPT_KEY: key},
            record_exception=False,
            set_status_on_exception=False,
        ) as span:
            stmt = (
                select(
                    Prompt.id,
                    Prompt.key,
                    PromptVersion.id,
                    PromptVersion.version,
                    PromptVersion.system_prompt,
                    PromptVersion.knowledge_base_id,
                    PromptVersion.knowledge_strategy,
                )
                .join(PromptVersion, PromptVersion.prompt_id == Prompt.id)
                .where(
                    Prompt.key == key,
                    PromptVersion.status == PromptVersionStatus.ACTIVE.value
                    if version is None
                    else PromptVersion.version == version,
                )
            )
            try:
                async with self._session_factory() as session:
                    row = (await session.execute(stmt)).one_or_none()
            except Exception:
                mark_span_error(span, "database_error")
                raise
            if row is None:
                error: AppError = (
                    PromptNotConfiguredError() if version is None else PromptVersionNotFoundError()
                )
                mark_span_error(span, error.code)
                raise error
            strategy: Literal["full_context", "retrieval"] | None = None
            if row[6] == "full_context":
                strategy = "full_context"
            elif row[6] == "retrieval":
                strategy = "retrieval"
            active = ResolvedPrompt(
                prompt_id=row[0],
                key=row[1],
                version_id=row[2],
                version=row[3],
                system_prompt=row[4],
                knowledge_base_id=row[5],
                knowledge_strategy=strategy,
            )
            span.set_attributes(
                {
                    semconv.AIOPS_PROMPT_VERSION: active.version,
                    semconv.AIOPS_PROMPT_VERSION_ID: str(active.version_id),
                }
            )
            return active
