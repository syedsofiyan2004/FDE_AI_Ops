import pytest
from alembic import command
from sqlalchemy import select, text
from sqlalchemy.engine import URL
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from app.core.config import Settings
from app.modules.prompts import seed_data
from app.modules.prompts.models import Prompt, PromptVersion, PromptVersionStatus
from app.modules.prompts.resolver import PromptResolver
from app.modules.runtime_config.models import RuntimeConfigVersion
from app.modules.runtime_config.service import initial_runtime_values, seed_runtime_config
from app.seed import seed_prompts
from scripts.test_target import Target
from tests.integration.harness import activate_new_version, run_alembic
from tests.support import PROMPT_KEY

pytestmark = pytest.mark.integration


async def _public_tables(url: URL) -> set[str]:
    engine = create_async_engine(url, poolclass=NullPool)
    try:
        async with engine.connect() as connection:
            rows = await connection.execute(
                text("SELECT tablename FROM pg_tables WHERE schemaname = 'public'")
            )
            return {row[0] for row in rows}
    finally:
        await engine.dispose()


async def test_migration_downgrades_to_base_and_upgrades_to_head_without_drift(
    test_database_url: URL,
    target: Target,
) -> None:
    await run_alembic(target, test_database_url, command.downgrade, "base")
    assert await _public_tables(test_database_url) == {"alembic_version"}

    await run_alembic(target, test_database_url, command.upgrade, "head")
    assert await _public_tables(test_database_url) == {
        "alembic_version",
        "prompts",
        "prompt_versions",
        "users",
        "user_role_bundles",
        "sessions",
        "sign_in_windows",
        "audit_events",
        "runtime_config_versions",
    }

    await run_alembic(target, test_database_url, command.check)


async def test_seed_is_idempotent(seeded: async_sessionmaker[AsyncSession]) -> None:
    versions = (
        select(Prompt.key, PromptVersion.version, PromptVersion.status)
        .join(PromptVersion, PromptVersion.prompt_id == Prompt.id, isouter=True)
        .order_by(Prompt.key, PromptVersion.version)
    )
    async with seeded() as session:
        before = (await session.execute(versions)).all()
    assert await seed_prompts(seeded) is False
    async with seeded() as session:
        after = (await session.execute(versions)).all()
    assert after == before
    assert after == [
        (key, 1, PromptVersionStatus.ACTIVE.value)
        for key in (seed_data.BUSINESS_POLICY_ASSISTANT_KEY, seed_data.EMPLOYEE_IT_SUPPORT_KEY)
    ]


async def test_runtime_seed_is_idempotent_and_database_enforces_one_active_row(
    settings: Settings, seeded: async_sessionmaker[AsyncSession]
) -> None:
    assert not await seed_runtime_config(
        seeded, settings.model_copy(update={"llm_temperature": 1.75})
    )
    async with seeded() as session:
        rows = list(await session.scalars(select(RuntimeConfigVersion)))
        assert len(rows) == 1
        assert rows[0].version == 1
        assert rows[0].is_active
        assert rows[0].settings == initial_runtime_values(settings).model_dump()
        session.add(
            RuntimeConfigVersion(
                version=2,
                is_active=True,
                settings=rows[0].settings,
                change_note="Synthetic duplicate.",
            )
        )
        with pytest.raises(IntegrityError, match="uq_runtime_config_versions_one_active"):
            await session.commit()


async def test_partial_unique_index_rejects_a_second_active_version(
    seeded: async_sessionmaker[AsyncSession],
) -> None:
    async with seeded() as session:
        prompt_id = await session.scalar(select(Prompt.id).where(Prompt.key == PROMPT_KEY))
        session.add(
            PromptVersion(
                prompt_id=prompt_id,
                version=2,
                status=PromptVersionStatus.ACTIVE.value,
                system_prompt="Second active version.",
                created_by="system:integration-test",
            )
        )
        with pytest.raises(IntegrityError, match="uq_prompt_versions_one_active_per_prompt"):
            await session.commit()


async def test_a_second_draft_version_is_allowed(seeded: async_sessionmaker[AsyncSession]) -> None:
    async with seeded() as session, session.begin():
        prompt_id = await session.scalar(select(Prompt.id).where(Prompt.key == PROMPT_KEY))
        session.add(
            PromptVersion(
                prompt_id=prompt_id,
                version=2,
                status=PromptVersionStatus.DRAFT.value,
                system_prompt="Draft version.",
                created_by="system:integration-test",
            )
        )


async def test_blank_system_prompt_is_rejected_by_the_database(
    seeded: async_sessionmaker[AsyncSession],
) -> None:
    async with seeded() as session:
        prompt_id = await session.scalar(select(Prompt.id).where(Prompt.key == PROMPT_KEY))
        session.add(
            PromptVersion(
                prompt_id=prompt_id,
                version=2,
                system_prompt="   ",
                created_by="system:integration-test",
            )
        )
        with pytest.raises(IntegrityError, match="ck_prompt_versions_system_prompt_not_blank"):
            await session.commit()


async def test_resolver_returns_the_active_version_and_follows_a_switch_without_restart(
    seeded: async_sessionmaker[AsyncSession],
) -> None:
    resolver = PromptResolver(seeded)

    first = await resolver.resolve_active(PROMPT_KEY)
    await activate_new_version(seeded, version=2, system_prompt="Synthetic version two.")
    second = await resolver.resolve_active(PROMPT_KEY)

    assert first.version == 1
    assert (second.version, second.system_prompt) == (2, "Synthetic version two.")
    assert second.version_id != first.version_id
