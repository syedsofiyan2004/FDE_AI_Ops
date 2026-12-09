"""Reset only positively verified, run-owned regression storage."""

import asyncio

from alembic import command

from scripts.test_target import Target
from tests.integration.harness import run_alembic


async def main() -> None:
    target = Target.load()
    await run_alembic(target, target.settings.database_url, command.downgrade, "base")


if __name__ == "__main__":
    asyncio.run(main())
