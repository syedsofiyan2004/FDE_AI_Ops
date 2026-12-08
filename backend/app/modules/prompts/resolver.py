import uuid
from dataclasses import dataclass

from opentelemetry import trace
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.errors import PromptNotConfiguredError
from app.modules.prompts.models import Prompt, PromptVersion, PromptVersionStatus

tracer = trace.get_tracer("aiops_hub.prompts")


@dataclass(frozen=True, slots=True)
class ActivePrompt:
    prompt_id: uuid.UUID
    key: str
    version_id: uuid.UUID
    version: int
    system_prompt: str


class PromptResolver:
    """Reads the currently active version of a prompt from the registry."""

    def __init__(self, session_factory: async_sessionmaker[AsyncSession]) -> None:
        self._session_factory = session_factory

    async def resolve_active(self, key: str) -> ActivePrompt:
        with tracer.start_as_current_span(
            "prompt.resolve_active", attributes={"aiops.prompt.key": key}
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
            async with self._session_factory() as session:
                row = (await session.execute(stmt)).one_or_none()
            if row is None:
                span.set_attribute("error.type", PromptNotConfiguredError.code)
                raise PromptNotConfiguredError(f"no active version for prompt key {key!r}")
            active = ActivePrompt(
                prompt_id=row[0], key=row[1], version_id=row[2], version=row[3], system_prompt=row[4]
            )
            span.set_attributes(
                {"aiops.prompt.version": active.version, "aiops.prompt.version_id": str(active.version_id)}
            )
            return active
