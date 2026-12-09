"""Integration fixtures. PostgreSQL and Ollama must be running; if they are not, tests fail."""

from collections.abc import AsyncIterator

import pytest
from alembic import command
from sqlalchemy import delete
from sqlalchemy.engine import URL
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.config import Settings
from app.db.provision import provision
from app.db.session import create_db_engine, create_session_factory
from app.modules.iam.models import SignInWindow, User, UserRoleBundle, UserSession
from app.modules.iam.service import IdentityService
from app.modules.prompts.models import Prompt, PromptVersion
from app.modules.runtime_config.models import RuntimeConfigVersion
from app.modules.runtime_config.service import seed_runtime_config
from app.seed import seed_prompts
from scripts.test_target import Target
from tests.integration.harness import run_alembic


@pytest.fixture(scope="session")
def target() -> Target:
    target = Target.load()
    target.verify_postgres_port()
    target.verify_trace_ports()
    return target


@pytest.fixture(scope="session")
def settings(target: Target) -> Settings:
    return target.settings.model_copy(update={"app_env": "test", "llm_max_output_tokens": 96})


@pytest.fixture(scope="session")
async def test_database_url(settings: Settings, target: Target) -> URL:
    """Verify ownership before a migration, including when invoked directly with pytest."""
    await run_alembic(target, settings.database_url, command.upgrade, "head")
    await provision(settings, target.verify_connection)
    return settings.database_url


@pytest.fixture
async def session_factory(
    test_database_url: URL,
) -> AsyncIterator[async_sessionmaker[AsyncSession]]:
    engine = create_db_engine(test_database_url)
    try:
        yield create_session_factory(engine)
    finally:
        await engine.dispose()


@pytest.fixture
async def identities(
    session_factory: async_sessionmaker[AsyncSession], target: Target
) -> IdentityService:
    """Start each test with no accounts, sessions or sign-in throttling windows."""
    async with session_factory.begin() as session:
        await target.verify_connection(await session.connection())
        for table in (SignInWindow, UserSession, UserRoleBundle, User):
            await session.execute(delete(table))
    return IdentityService(session_factory)


@pytest.fixture
async def seeded(
    session_factory: async_sessionmaker[AsyncSession],
    settings: Settings,
    target: Target,
) -> async_sessionmaker[AsyncSession]:
    """Reset the dedicated test database's prompt and runtime configuration registries."""
    async with session_factory() as session, session.begin():
        await target.verify_connection(await session.connection())
        await session.execute(delete(PromptVersion))
        await session.execute(delete(Prompt))
        await session.execute(delete(RuntimeConfigVersion))
    assert await seed_prompts(session_factory) is True
    assert await seed_runtime_config(session_factory, settings) is True
    return session_factory
