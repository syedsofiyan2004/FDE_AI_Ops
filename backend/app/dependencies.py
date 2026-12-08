from dataclasses import dataclass

from fastapi import Request
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.config import Settings
from app.modules.ai_engine.engine import ActivePromptSource, ExecutionEngine
from app.modules.ai_engine.ollama import OllamaChatBackend
from app.modules.iam.service import IdentityService
from app.modules.prompts.admin_service import PromptAdminService


@dataclass(frozen=True, slots=True)
class AppServices:
    """Process-wide services created in the application lifespan."""

    settings: Settings
    session_factory: async_sessionmaker[AsyncSession]
    ollama: OllamaChatBackend
    prompts: ActivePromptSource
    engine: ExecutionEngine
    identity: IdentityService
    prompt_admin: PromptAdminService


def get_services(request: Request) -> AppServices:
    services = getattr(request.app.state, "services", None)
    if not isinstance(services, AppServices):
        raise RuntimeError("application services are not initialised")
    return services
