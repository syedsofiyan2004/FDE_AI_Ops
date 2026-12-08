"""Integration fixtures. PostgreSQL and Ollama must be running; if they are not, tests fail."""

from collections.abc import AsyncIterator

import pytest
from alembic import command
from sqlalchemy import delete, text
from sqlalchemy.engine import URL
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.config import Settings
from app.db.session import create_db_engine, create_session_factory
from app.modules.iam.models import SignInWindow, User, UserRoleBundle, UserSession
from app.modules.iam.service import IdentityService
from app.modules.prompts.models import Prompt, PromptVersion
from app.modules.runtime_config.models import RuntimeConfigVersion
from app.modules.runtime_config.service import seed_runtime_config
from app.seed import seed_prompts
from tests.integration.harness import run_alembic

TEST_DATABASE = "aiops_hub_test"


@pytest.fixture(scope="session")
def settings() -> Settings:
    """Real settings from the environment, pointed at the dedicated test database."""
    return Settings().model_copy(
        update={"postgres_db": TEST_DATABASE, "app_env": "test", "llm_max_output_tokens": 96}
    )


@pytest.fixture(scope="session")
async def test_database_url(settings: Settings) -> URL:
    """Create the test database if it does not exist (it is never dropped) and migrate it."""
    admin = create_async_engine(
        settings.database_url_for("postgres"), isolation_level="AUTOCOMMIT", hide_parameters=True
    )
    try:
        async with admin.connect() as connection:
            exists = await connection.scalar(
                text("SELECT 1 FROM pg_database WHERE datname = :name"), {"name": TEST_DATABASE}
            )
            if exists is None:
                await connection.execute(text("CREATE DATABASE aiops_hub_test"))
    finally:
        await admin.dispose()
    await run_alembic(settings.database_url, command.upgrade, "head")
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
async def identities(session_factory: async_sessionmaker[AsyncSession]) -> IdentityService:
    """Start each test with no accounts, sessions or sign-in throttling windows."""
    async with session_factory.begin() as session:
        for table in (SignInWindow, UserSession, UserRoleBundle, User):
            await session.execute(delete(table))
    return IdentityService(session_factory)


@pytest.fixture
async def seeded(
    session_factory: async_sessionmaker[AsyncSession],
    settings: Settings,
) -> async_sessionmaker[AsyncSession]:
    """Reset the dedicated test database's prompt and runtime configuration registries."""
    async with session_factory() as session, session.begin():
        await session.execute(delete(PromptVersion))
        await session.execute(delete(Prompt))
        await session.execute(delete(RuntimeConfigVersion))
    assert await seed_prompts(session_factory) is True
    assert await seed_runtime_config(session_factory, settings) is True
    return session_factory
