"""Idempotently seeds the prompt and runtime configuration registries: `python -m app.seed`."""

import asyncio
import logging
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.config import get_settings
from app.db.session import create_db_engine, create_session_factory
from app.modules.prompts import seed_data
from app.modules.prompts.models import Prompt, PromptVersion, PromptVersionStatus
from app.modules.runtime_config.service import seed_runtime_config

logger = logging.getLogger("aiops_hub.seed")

SEED_ACTOR = "system:seed"


async def seed_prompts(session_factory: async_sessionmaker[AsyncSession]) -> bool:
    """Create the employee IT support prompt with an active v1 if it does not exist.

    Returns True when rows were inserted, False when the prompt already existed.
    """
    async with session_factory() as session, session.begin():
        existing = await session.scalar(
            select(Prompt.id).where(Prompt.key == seed_data.EMPLOYEE_IT_SUPPORT_KEY)
        )
        if existing is not None:
            return False
        prompt = Prompt(
            key=seed_data.EMPLOYEE_IT_SUPPORT_KEY,
            name=seed_data.EMPLOYEE_IT_SUPPORT_NAME,
            description=seed_data.EMPLOYEE_IT_SUPPORT_DESCRIPTION,
        )
        prompt.versions.append(
            PromptVersion(
                version=1,
                status=PromptVersionStatus.ACTIVE.value,
                system_prompt=seed_data.EMPLOYEE_IT_SUPPORT_SYSTEM_PROMPT_V1,
                change_note="Initial synthetic seed.",
                created_by=SEED_ACTOR,
                activated_at=datetime.now(UTC),
            )
        )
        session.add(prompt)
    return True


async def _main() -> None:
    settings = get_settings()
    engine = create_db_engine(settings.database_url)
    try:
        sessions = create_session_factory(engine)
        prompts_inserted = await seed_prompts(sessions)
        config_inserted = await seed_runtime_config(sessions, settings)
    finally:
        await engine.dispose()
    logger.info(
        "seed complete: prompts_inserted=%s config_inserted=%s", prompts_inserted, config_inserted
    )


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s %(message)s")
    asyncio.run(_main())
