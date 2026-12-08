from opentelemetry import trace
from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor

from app.core.config import Settings


def build_resource(settings: Settings) -> Resource:
    return Resource.create(
        {
            "service.name": settings.otel_service_name,
            "service.version": settings.service_version,
            "deployment.environment.name": settings.app_env,
        }
    )


def build_tracer_provider(settings: Settings) -> TracerProvider:
    provider = TracerProvider(resource=build_resource(settings))
    exporter = OTLPSpanExporter(endpoint=settings.otlp_traces_endpoint, timeout=10)
    provider.add_span_processor(BatchSpanProcessor(exporter))
    return provider


def format_trace_id(trace_id: int) -> str:
    return format(trace_id, "032x")


def current_trace_id() -> str | None:
    context = trace.get_current_span().get_span_context()
    return format_trace_id(context.trace_id) if context.is_valid else None
