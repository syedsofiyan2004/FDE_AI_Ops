import asyncio
from logging.config import fileConfig

from alembic import context
from sqlalchemy.engine import URL, Connection
from sqlalchemy.ext.asyncio import create_async_engine
from sqlalchemy.pool import NullPool

from app.core.config import get_settings
from app.db.base import Base
from app.modules.audit import models as _audit_models  # noqa: F401  # registers the tables
from app.modules.iam import models as _iam_models  # noqa: F401  # registers the tables
from app.modules.knowledge import models as _knowledge_models  # noqa: F401  # registers the tables
from app.modules.prompts import models as _prompt_models  # noqa: F401  # registers the tables
from app.modules.runtime_config import models as _runtime_models  # noqa: F401  # registers the tables

config = context.config

if config.config_file_name is not None and config.attributes.get("configure_logger", True):
    fileConfig(config.config_file_name, disable_existing_loggers=False)

target_metadata = Base.metadata


def _database_url() -> URL:
    """Tests pass `database_url` through `Config.attributes`; otherwise use the app settings."""
    url = config.attributes.get("database_url")
    target = url if isinstance(url, URL) else get_settings().database_url
    if target.database == "aiops_hub_test":
        raise RuntimeError("The retained research database is not a migration target.")
    return target


def run_migrations_offline() -> None:
    context.configure(
        url=_database_url().render_as_string(hide_password=True),
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )
    with context.begin_transaction():
        context.run_migrations()


def _run_migrations(connection: Connection) -> None:
    context.configure(connection=connection, target_metadata=target_metadata, compare_type=True)
    with context.begin_transaction():
        context.run_migrations()


async def _run_async_migrations() -> None:
    engine = create_async_engine(_database_url(), poolclass=NullPool, hide_parameters=True)
    try:
        async with engine.connect() as connection:
            verify = config.attributes.get("verify_target")
            if verify is not None:
                await verify(connection)
                await connection.rollback()
            await connection.run_sync(_run_migrations)
    finally:
        await engine.dispose()


if context.is_offline_mode():
    run_migrations_offline()
else:
    asyncio.run(_run_async_migrations())
