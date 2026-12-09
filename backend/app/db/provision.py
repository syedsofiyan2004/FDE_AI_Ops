"""Set the runtime role's credential after the local schema migration."""

import asyncio
from collections.abc import Awaitable, Callable

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncConnection

from app.core.config import Settings, get_settings
from app.db.session import create_db_engine


async def provision(
    settings: Settings | None = None,
    verify_target: Callable[[AsyncConnection], Awaitable[None]] | None = None,
) -> None:
    settings = settings or get_settings()
    password = settings.application_password.get_secret_value()
    engine = create_db_engine(settings.database_url)
    try:
        async with engine.begin() as connection:
            if verify_target is not None:
                await verify_target(connection)
            await connection.execute(text("SET LOCAL log_statement = 'none'"))
            await connection.execute(text("SET LOCAL log_min_error_statement = 'panic'"))
            await connection.execute(text("SET LOCAL log_error_verbosity = 'terse'"))
            await connection.execute(text("SET LOCAL log_parameter_max_length_on_error = 0"))
            await connection.execute(text("SET LOCAL password_encryption = 'scram-sha-256'"))
            # PostgreSQL utility commands don't accept bind parameters. Bind to a temporary
            # function instead; the server quotes the value as an SQL literal.
            await connection.execute(
                text("""
                CREATE FUNCTION pg_temp.set_runtime_password(value text) RETURNS void
                LANGUAGE plpgsql AS $$
                BEGIN
                    EXECUTE format('ALTER ROLE aiops_runtime LOGIN PASSWORD %L', value);
                END
                $$
            """)
            )
            await connection.execute(
                text("SELECT pg_temp.set_runtime_password(:password)"), {"password": password}
            )
    finally:
        await engine.dispose()


if __name__ == "__main__":
    try:
        asyncio.run(provision())
    except Exception as exc:
        raise SystemExit(
            f"Runtime database credential setup failed ({type(exc).__name__})."
        ) from None
