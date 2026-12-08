import uuid
from dataclasses import dataclass

from opentelemetry import trace
from opentelemetry.trace import TracerProvider
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core import semconv
from app.core.errors import PromptNotConfiguredError
from app.core.telemetry import mark_span_error
from app.modules.prompts.models import Prompt, PromptVersion, PromptVersionStatus


@dataclass(frozen=True, slots=True)
class ActivePrompt:
    prompt_id: uuid.UUID
    key: str
    version_id: uuid.UUID
    version: int
    system_prompt: str


class PromptResolver:
    """Reads the currently active version of a prompt from the registry."""

    def __init__(
        self,
        session_factory: async_sessionmaker[AsyncSession],
        *,
        tracer_provider: TracerProvider | None = None,
    ) -> None:
        self._session_factory = session_factory
        self._tracer = trace.get_tracer("aiops_hub.prompts", tracer_provider=tracer_provider)

    async def resolve_active(self, key: str) -> ActivePrompt:
        with self._tracer.start_as_current_span(
            "prompt.resolve_active",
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
                )
                .join(PromptVersion, PromptVersion.prompt_id == Prompt.id)
                .where(Prompt.key == key, PromptVersion.status == PromptVersionStatus.ACTIVE.value)
            )
            try:
                async with self._session_factory() as session:
                    row = (await session.execute(stmt)).one_or_none()
            except Exception:
                mark_span_error(span, "database_error")
                raise
            if row is None:
                mark_span_error(span, PromptNotConfiguredError.code)
                raise PromptNotConfiguredError("no active version for the requested prompt key")
            active = ActivePrompt(
                prompt_id=row[0],
                key=row[1],
                version_id=row[2],
                version=row[3],
                system_prompt=row[4],
            )
            span.set_attributes(
                {
                    semconv.AIOPS_PROMPT_VERSION: active.version,
                    semconv.AIOPS_PROMPT_VERSION_ID: str(active.version_id),
                }
            )
            return active
