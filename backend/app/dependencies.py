from dataclasses import dataclass

from fastapi import Request
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.config import Settings
from app.modules.ai_engine.engine import ExecutionEngine, PromptSource
from app.modules.ai_engine.ollama import OllamaChatBackend
from app.modules.iam.service import IdentityService
from app.modules.prompts.admin_service import PromptAdminService
from app.modules.runtime_config.service import RuntimeConfiguration
from app.modules.trace_query.service import TraceExplorer


@dataclass(frozen=True, slots=True)
class AppServices:
    """Process-wide services created in the application lifespan."""

    settings: Settings
    session_factory: async_sessionmaker[AsyncSession]
    ollama: OllamaChatBackend
    prompts: PromptSource
    engine: ExecutionEngine
    identity: IdentityService
    prompt_admin: PromptAdminService
    runtime_config: RuntimeConfiguration
    traces: TraceExplorer


def get_services(request: Request) -> AppServices:
    services = getattr(request.app.state, "services", None)
    if not isinstance(services, AppServices):
        raise RuntimeError("application services are not initialised")
    return services
