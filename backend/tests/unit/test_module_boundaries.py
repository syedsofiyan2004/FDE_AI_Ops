"""Check static imports in the modular monolith without another runtime dependency."""

import ast
from collections.abc import Iterator
from importlib.util import resolve_name
from pathlib import Path

PUBLIC_CROSS_MODULE = {
    "ai_engine": {"policy", "types"},
    "audit": {"service"},
    "iam": {"http", "permissions", "schemas"},
    "prompts": {"admin_schemas", "resolver"},
    "runtime_config": {"schemas"},
}
HTTP_CLIENTS = {"httpx", "requests", "aiohttp", "urllib.request", "http.client"}
HTTP_ADAPTERS = {
    "app.modules.ai_engine.bedrock",
    "app.modules.ai_engine.ollama",
    "app.modules.trace_query.client",
}
PUBLIC_OLLAMA = {
    "app.modules.ai_engine.ollama.MODEL_NAME_PATTERN",
    "app.modules.ai_engine.ollama.ModelNotInstalledError",
    "app.modules.ai_engine.ollama.OllamaModelEntry",
    "app.modules.ai_engine.ollama.verify_local_model",
}


def _imports(source: str, package: str) -> Iterator[tuple[int, str]]:
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            for name in node.names:
                yield node.lineno, name.name
        elif isinstance(node, ast.ImportFrom):
            base = node.module or ""
            if node.level:
                base = resolve_name("." * node.level + base, package)
            for name in node.names:
                yield node.lineno, f"{base}.{name.name}"


def _violations(source: str, module: str) -> list[str]:
    path = module.split(".")
    owner = path[2] if path[1] == "modules" and len(path) > 2 else None
    result: list[str] = []
    for line, name in _imports(source, module.rsplit(".", 1)[0]):
        parts = name.split(".")
        problem = None
        if path[1] in {"core", "db"} and (
            name.startswith(("app.modules", "app.dependencies", "app.main"))
        ):
            problem = "platform code depends on a domain or the application"
        elif owner == "ai_engine" and (
            parts[0] in {"fastapi", "starlette"} or name.startswith("app.dependencies")
        ):
            problem = "AI engine depends on HTTP routing"
        elif (
            owner
            and parts[:2] == ["app", "modules"]
            and (
                len(parts) < 4
                or (
                    parts[2] != owner
                    and parts[3] not in PUBLIC_CROSS_MODULE.get(parts[2], set())
                    and name not in PUBLIC_OLLAMA
                )
            )
        ):
            problem = "cross-module import is not a public interface"
        if (
            owner
            and module not in HTTP_ADAPTERS
            and any(name == client or name.startswith(f"{client}.") for client in HTTP_CLIENTS)
        ):
            problem = "outbound HTTP belongs in a provider or Jaeger adapter"
        if problem:
            result.append(f"{module}:{line}: {name}: {problem}")
    return result


def test_modular_monolith_import_boundaries() -> None:
    root = Path(__file__).resolve().parents[2]
    errors = []
    for path in sorted((root / "app").rglob("*.py")):
        module = ".".join(path.relative_to(root).with_suffix("").parts)
        errors.extend(_violations(path.read_text(encoding="utf-8"), module))
    assert not errors, "\n".join(errors)


def test_checker_rejects_representative_boundary_breaks() -> None:
    assert _violations("from ..prompts import models", "app.modules.assistant.router")
    assert _violations("from fastapi import Depends", "app.modules.ai_engine.engine")
    assert _violations("from app import modules", "app.core.config")
    assert _violations("from app.modules import audit", "app.db.provision")
    assert _violations("from urllib import request", "app.modules.prompts.admin_service")
    assert _violations(
        "from app.modules.ai_engine.ollama import OllamaChatBackend", "app.modules.health.router"
    )
    assert _violations(
        "from app.modules.ai_engine.bedrock import BedrockChatBackend",
        "app.modules.runtime_config.service",
    )
    assert not _violations("import httpx", "app.modules.ai_engine.bedrock")
    assert not _violations("from ..audit.service import record_event", "app.modules.iam.service")
