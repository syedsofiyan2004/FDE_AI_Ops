"""Application factory: `uvicorn app.main:create_app --factory`."""

import asyncio
import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager, suppress

import httpx
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from opentelemetry.instrumentation.httpx import HTTPXClientInstrumentor
from opentelemetry.instrumentation.sqlalchemy import SQLAlchemyInstrumentor
from opentelemetry.sdk.trace.export import SpanExporter

from app.core.config import Settings, get_settings
from app.core.errors import CatchAllErrorsMiddleware, register_error_handlers
from app.core.http_boundary import BoundedRequestBody, TrustedHttpTrace
from app.core.telemetry import build_tracer_provider
from app.db.session import create_db_engine, create_session_factory
from app.dependencies import AppServices
from app.modules.ai_engine.bedrock import BedrockChatBackend
from app.modules.ai_engine.engine import ExecutionEngine
from app.modules.ai_engine.ollama import OllamaChatBackend, OllamaEmbeddingBackend
from app.modules.ai_engine.policy import bedrock_targets, knowledge_egress_policy
from app.modules.assistant.limits import AssistantLimit
from app.modules.assistant.playground import router as playground_router
from app.modules.assistant.router import router as assistant_router
from app.modules.assistant.workspace import router as workspace_router
from app.modules.audit.router import router as audit_router
from app.modules.health.router import router as health_router
from app.modules.iam.http import PrivateApiResponses
from app.modules.iam.router import auth_router, users_router
from app.modules.iam.service import IdentityService
from app.modules.knowledge.retrieval import KnowledgeRetriever
from app.modules.knowledge.router import router as knowledge_router
from app.modules.knowledge.service import KnowledgeAdminService
from app.modules.knowledge.worker import EmbeddingWorker
from app.modules.prompts.admin_router import router as prompt_admin_router
from app.modules.prompts.admin_service import PromptAdminService
from app.modules.prompts.resolver import PromptResolver
from app.modules.runtime_config.router import router as runtime_config_router
from app.modules.runtime_config.service import RuntimeConfiguration
from app.modules.trace_query.client import JaegerQueryClient
from app.modules.trace_query.router import router as trace_router
from app.modules.trace_query.service import TraceExplorer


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
            trust_env=False,
        )
        HTTPXClientInstrumentor.instrument_client(http, tracer_provider=tracer_provider)
        jaeger_http = httpx.AsyncClient(
            base_url=settings.jaeger_query_url_str,
            trust_env=False,
            timeout=settings.jaeger_query_timeout_seconds,
        )
        session_factory = create_session_factory(db_engine)
        ollama = OllamaChatBackend(http, settings)
        key = settings.bedrock_model_api_key
        targets = bedrock_targets(settings.bedrock_approved_profiles)
        bedrock_http = (
            httpx.AsyncClient(trust_env=False)
            if settings.bedrock_trial_enabled
            and settings.app_env == "local"
            and settings.model_deployment_mode == "research"
            and key
            else None
        )
        bedrock = (
            BedrockChatBackend(bedrock_http, key, targets)
            if bedrock_http is not None and key is not None
            else None
        )
        egress = knowledge_egress_policy(
            settings.bedrock_knowledge_egress,
            settings.bedrock_knowledge_targets,
            settings.bedrock_knowledge_approval_reference,
            targets if bedrock is not None else (),
        )
        prompts = PromptResolver(session_factory, tracer_provider=tracer_provider)
        configuration = RuntimeConfiguration(
            session_factory,
            ollama,
            bedrock_enabled=bedrock is not None,
            bedrock_targets=targets,
            knowledge_egress=egress,
        )
        embeddings = OllamaEmbeddingBackend(ollama, http, settings)
        retriever = KnowledgeRetriever(session_factory)
        worker = EmbeddingWorker(
            session_factory,
            embeddings,
            poll_seconds=settings.knowledge_worker_poll_seconds,
            tracer_provider=tracer_provider,
        )
        identity = IdentityService(session_factory)
        knowledge_admin = KnowledgeAdminService(session_factory, identity, worker)
        engine = ExecutionEngine(
            prompts=prompts,
            backend=ollama,
            configuration=configuration,
            tracer_provider=tracer_provider,
            bedrock=bedrock,
            knowledge=retriever,
            embeddings=embeddings,
            egress=egress,
        )
        app.state.services = AppServices(
            settings=settings,
            session_factory=session_factory,
            ollama=ollama,
            prompts=prompts,
            engine=engine,
            assistant_limit=AssistantLimit(
                settings.assistant_starts_per_minute, settings.assistant_concurrent_requests
            ),
            identity=identity,
            prompt_admin=PromptAdminService(session_factory, knowledge_admin),
            runtime_config=configuration,
            traces=TraceExplorer(JaegerQueryClient(jaeger_http), settings.otel_service_name),
            knowledge_admin=knowledge_admin,
            knowledge=retriever,
            embeddings=embeddings,
        )
        worker_task = (
            asyncio.create_task(worker.run()) if settings.knowledge_worker_enabled else None
        )
        try:
            yield
        finally:
            if worker_task is not None:
                worker_task.cancel()
                with suppress(asyncio.CancelledError):
                    await worker_task
            if bedrock_http is not None:
                await bedrock_http.aclose()
            await jaeger_http.aclose()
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
    app.include_router(runtime_config_router, prefix="/api/v1/admin")
    app.include_router(playground_router, prefix="/api/v1/admin")
    app.include_router(trace_router, prefix="/api/v1/admin")
    app.include_router(workspace_router, prefix="/api/v1/admin")
    app.include_router(knowledge_router, prefix="/api/v1/admin")
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_allowed_origins,
        allow_methods=["GET", "POST", "PUT", "DELETE"],
        allow_headers=["Content-Type"],
    )
    app.add_middleware(BoundedRequestBody)
    app.add_middleware(CatchAllErrorsMiddleware)
    app.add_middleware(PrivateApiResponses)
    app.add_middleware(TrustedHttpTrace, provider=tracer_provider, paths=app.openapi()["paths"])
    return app
