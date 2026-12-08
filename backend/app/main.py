"""Application factory: `uvicorn app.main:create_app --factory`."""

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import httpx
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
from opentelemetry.instrumentation.httpx import HTTPXClientInstrumentor
from opentelemetry.instrumentation.sqlalchemy import SQLAlchemyInstrumentor
from opentelemetry.sdk.trace.export import SpanExporter

from app.core.config import Settings, get_settings
from app.core.errors import CatchAllErrorsMiddleware, register_error_handlers
from app.core.telemetry import build_tracer_provider
from app.db.session import create_db_engine, create_session_factory
from app.dependencies import AppServices
from app.modules.ai_engine.engine import ExecutionEngine
from app.modules.ai_engine.ollama import OllamaChatBackend
from app.modules.ai_engine.types import ModelSettings
from app.modules.assistant.router import router as assistant_router
from app.modules.audit.router import router as audit_router
from app.modules.health.router import router as health_router
from app.modules.iam.http import PrivateApiResponses
from app.modules.iam.router import auth_router, users_router
from app.modules.iam.service import IdentityService
from app.modules.prompts.admin_router import router as prompt_admin_router
from app.modules.prompts.admin_service import PromptAdminService
from app.modules.prompts.resolver import PromptResolver

OLLAMA_CONNECT_TIMEOUT_SECONDS = 5.0


def _configure_logging() -> None:
    logger = logging.getLogger("aiops_hub")
    if not logger.handlers:
        handler = logging.StreamHandler()
        handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s %(message)s"))
        logger.addHandler(handler)
        logger.setLevel(logging.INFO)


def create_app(
    settings: Settings | None = None, *, span_exporter: SpanExporter | None = None
) -> FastAPI:
    settings = settings or get_settings()
    _configure_logging()
    tracer_provider = build_tracer_provider(settings, span_exporter)
    db_instrumentor = SQLAlchemyInstrumentor()  # type: ignore[no-untyped-call]  # untyped upstream

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        db_engine = create_db_engine(settings.application_database_url)
        db_instrumentor.instrument(engine=db_engine.sync_engine, tracer_provider=tracer_provider)
        http = httpx.AsyncClient(
            base_url=settings.ollama_base_url_str,
            timeout=httpx.Timeout(
                settings.llm_timeout_seconds, connect=OLLAMA_CONNECT_TIMEOUT_SECONDS
            ),
        )
        HTTPXClientInstrumentor.instrument_client(http, tracer_provider=tracer_provider)
        session_factory = create_session_factory(db_engine)
        ollama = OllamaChatBackend(http, keep_alive=settings.ollama_keep_alive)
        prompts = PromptResolver(session_factory, tracer_provider=tracer_provider)
        engine = ExecutionEngine(
            prompts=prompts,
            backend=ollama,
            model_settings=ModelSettings(
                model=settings.ollama_model,
                temperature=settings.llm_temperature,
                max_output_tokens=settings.llm_max_output_tokens,
            ),
            tracer_provider=tracer_provider,
        )
        app.state.services = AppServices(
            settings=settings,
            session_factory=session_factory,
            ollama=ollama,
            prompts=prompts,
            engine=engine,
            identity=IdentityService(session_factory),
            prompt_admin=PromptAdminService(session_factory),
        )
        try:
            yield
        finally:
            await http.aclose()
            db_instrumentor.uninstrument()
            await db_engine.dispose()
            tracer_provider.shutdown()

    app = FastAPI(
        title="AI Operations Hub API",
        version=settings.service_version,
        lifespan=lifespan,
        docs_url=None,
        redoc_url=None,
        openapi_url="/api/v1/openapi.json",
    )
    app.state.tracer_provider = tracer_provider
    register_error_handlers(app)
    app.include_router(health_router, prefix="/api/v1/health")
    app.include_router(assistant_router, prefix="/api/v1/assistant")
    app.include_router(auth_router, prefix="/api/v1/auth")
    app.include_router(prompt_admin_router, prefix="/api/v1/admin/prompts")
    app.include_router(users_router, prefix="/api/v1/admin/users")
    app.include_router(audit_router, prefix="/api/v1/admin/audit-events")
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_allowed_origins,
        allow_methods=["GET", "POST"],
        allow_headers=["Content-Type"],
    )
    app.add_middleware(CatchAllErrorsMiddleware)
    app.add_middleware(PrivateApiResponses)
    FastAPIInstrumentor.instrument_app(
        app,
        tracer_provider=tracer_provider,
        excluded_urls="/api/v1/health/live",
        exclude_spans=["receive", "send"],
    )
    return app
