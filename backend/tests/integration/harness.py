"""Helpers for tests that run the real application against real PostgreSQL and Ollama."""

import asyncio
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import httpx
from alembic.config import Config
from fastapi import FastAPI
from opentelemetry.sdk.trace import ReadableSpan
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter
from sqlalchemy import select, update
from sqlalchemy.engine import URL
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.config import Settings
from app.main import create_app
from app.modules.prompts.models import Prompt, PromptVersion, PromptVersionStatus
from scripts.test_target import Target
from tests.support import PROMPT_KEY

BACKEND_DIR = Path(__file__).resolve().parents[2]
MESSAGES_URL = "/api/v1/assistant/messages"


def alembic_config(url: URL) -> Config:
    config = Config(str(BACKEND_DIR / "alembic.ini"))
    config.set_main_option("script_location", str(BACKEND_DIR / "alembic"))
    config.attributes["database_url"] = url
    config.attributes["configure_logger"] = False
    return config


async def run_alembic(target: Target, url: URL, command: Callable[..., Any], *args: str) -> None:
    """Alembic's async env calls `asyncio.run`, so it runs in a worker thread."""
    target.verify_postgres_port()
    config = alembic_config(url)
    config.attributes["verify_target"] = target.verify_connection
    await asyncio.to_thread(command, config, *args)


@dataclass
class LiveApi:
    client: httpx.AsyncClient
    app: FastAPI
    exporter: InMemorySpanExporter

    def spans(self, trace_id: str | None = None) -> list[ReadableSpan]:
        self.app.state.tracer_provider.force_flush()
        spans = self.exporter.get_finished_spans()
        if trace_id is None:
            return list(spans)
        return [span for span in spans if format(span.context.trace_id, "032x") == trace_id]


@asynccontextmanager
async def running_api(settings: Settings) -> AsyncIterator[LiveApi]:
    exporter = InMemorySpanExporter()
    app = create_app(settings, span_exporter=exporter)
    async with (
        app.router.lifespan_context(app),
        httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://testserver", timeout=300
        ) as client,
    ):
        yield LiveApi(client=client, app=app, exporter=exporter)


@dataclass
class ExportingApi:
    client: httpx.AsyncClient
    app: FastAPI

    def flush(self) -> None:
        assert self.app.state.tracer_provider.force_flush(), "spans were not exported to Jaeger"


@asynccontextmanager
async def exporting_api(settings: Settings) -> AsyncIterator[ExportingApi]:
    """The real application with its production exporter: spans go to Jaeger over OTLP."""
    app = create_app(settings)
    async with (
        app.router.lifespan_context(app),
        httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://testserver", timeout=300
        ) as client,
    ):
        yield ExportingApi(client=client, app=app)


async def activate_new_version(
    session_factory: async_sessionmaker[AsyncSession], version: int, system_prompt: str
) -> None:
    """Archive the active version and activate a new one in a single transaction."""
    async with session_factory() as session, session.begin():
        prompt_id = await session.scalar(select(Prompt.id).where(Prompt.key == PROMPT_KEY))
        await session.execute(
            update(PromptVersion)
            .where(
                PromptVersion.prompt_id == prompt_id,
                PromptVersion.status == PromptVersionStatus.ACTIVE.value,
            )
            .values(status=PromptVersionStatus.ARCHIVED.value)
        )
        session.add(
            PromptVersion(
                prompt_id=prompt_id,
                version=version,
                status=PromptVersionStatus.ACTIVE.value,
                system_prompt=system_prompt,
                change_note="Integration test version.",
                created_by="system:integration-test",
                activated_at=datetime.now(UTC),
            )
        )


async def archive_active_version(session_factory: async_sessionmaker[AsyncSession]) -> None:
    async with session_factory() as session, session.begin():
        await session.execute(
            update(PromptVersion)
            .where(PromptVersion.status == PromptVersionStatus.ACTIVE.value)
            .values(status=PromptVersionStatus.ARCHIVED.value)
        )
