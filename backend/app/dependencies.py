from collections.abc import Sequence
from dataclasses import dataclass
from typing import Protocol

from fastapi import Request
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.config import Settings
from app.modules.ai_engine.engine import ExecutionEngine, PromptSource
from app.modules.ai_engine.ollama import OllamaModelEntry
from app.modules.ai_engine.types import KnowledgeSource
from app.modules.assistant.limits import AssistantLimit
from app.modules.iam.service import IdentityService
from app.modules.knowledge.service import KnowledgeAdminService
from app.modules.prompts.admin_service import PromptAdminService
from app.modules.runtime_config.service import RuntimeConfiguration
from app.modules.trace_query.service import TraceExplorer


class LocalModels(Protocol):
    async def list_models(self) -> list[OllamaModelEntry]: ...

    async def local_model_names(self) -> list[str]: ...

    def verify_deployment_model(
        self, model: str, installed: Sequence[OllamaModelEntry]
    ) -> None: ...


class EmbeddingModelCheck(Protocol):
    async def ensure_model(self) -> None: ...


@dataclass(frozen=True, slots=True)
class AppServices:
    """Process-wide services created in the application lifespan."""

    settings: Settings
    session_factory: async_sessionmaker[AsyncSession]
    ollama: LocalModels
    prompts: PromptSource
    engine: ExecutionEngine
    assistant_limit: AssistantLimit
    identity: IdentityService
    prompt_admin: PromptAdminService
    runtime_config: RuntimeConfiguration
    traces: TraceExplorer
    knowledge_admin: KnowledgeAdminService
    knowledge: KnowledgeSource
    embeddings: EmbeddingModelCheck


def get_services(request: Request) -> AppServices:
    services = getattr(request.app.state, "services", None)
    if not isinstance(services, AppServices):
        raise RuntimeError("application services are not initialised")
    return services
