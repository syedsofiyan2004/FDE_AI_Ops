"""HTTP helpers shared by the response-quality evaluation scripts.

Evaluation tooling only: these scripts call the running local stack through its public admin API.
They are not part of the production application and add no code path to the model.
"""

import hashlib
import json
import subprocess
import sys
from datetime import UTC, datetime
from getpass import GetPassWarning, getpass
from pathlib import Path
from types import TracebackType
from typing import Any, Self
from urllib.parse import urlsplit
from warnings import catch_warnings, simplefilter

import httpx

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "evaluations" / "results"
PROMPT_KEY = "employee-it-support"
LOOPBACK_HOSTS = frozenset({"127.0.0.1", "localhost", "::1"})


class EvaluationError(Exception):
    pass


def loopback_url(value: str) -> str:
    parts = urlsplit(value)
    if parts.scheme != "http" or parts.hostname not in LOOPBACK_HOSTS:
        raise SystemExit(
            "Evaluation tooling only talks to services on this machine (http loopback)."
        )
    return value.rstrip("/")


def read_password(from_stdin: bool) -> str:
    if from_stdin:
        return sys.stdin.readline().rstrip("\r\n")
    try:
        with catch_warnings():
            simplefilter("error", GetPassWarning)
            return getpass("Password: ")
    except (GetPassWarning, EOFError):
        raise SystemExit(
            "Use a terminal with hidden input or supply the password on stdin."
        ) from None


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def utc_now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def git_commit() -> str | None:
    result = subprocess.run(
        ["git", "rev-parse", "HEAD"],  # noqa: S607  # git resolved from PATH on purpose
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=False,
    )
    return result.stdout.strip() or None


def new_output_path(name: str) -> Path:
    """A fresh results path; existing captures are never overwritten."""
    RESULTS.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    path = RESULTS / f"{stamp}-{name}"
    if path.exists():
        raise SystemExit(f"{path} already exists; refusing to overwrite a capture.")
    return path


def write_json(path: Path, data: object) -> None:
    with path.open("x", encoding="utf-8", newline="\n") as handle:
        json.dump(data, handle, indent=2, ensure_ascii=False)
        handle.write("\n")


def load_json(path: Path) -> Any:
    return json.loads(path.read_text(encoding="utf-8"))


class AdminSession:
    """A signed-in admin session with the CSRF headers the API requires for mutations."""

    def __init__(self, base_url: str, username: str, password: str, timeout: float) -> None:
        self.origin = f"{urlsplit(base_url).scheme}://{urlsplit(base_url).netloc}"
        self.client = httpx.Client(base_url=base_url, timeout=timeout, trust_env=False)
        self._credentials: dict[str, str] | None = {"username": username, "password": password}
        self.headers: dict[str, str] = {}

    def __enter__(self) -> Self:
        credentials, self._credentials = self._credentials, None
        response = self.client.post(
            "/api/v1/auth/login", headers={"Origin": self.origin}, json=credentials
        )
        if response.status_code != httpx.codes.OK:
            self.client.close()
            raise EvaluationError(f"sign-in failed with HTTP {response.status_code}")
        self.headers = {"Origin": self.origin, "X-CSRF-Token": self.client.cookies["aiops_csrf"]}
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        try:
            self.client.post("/api/v1/auth/logout", headers=self.headers)
        finally:
            self.client.close()

    def get_json(self, path: str) -> Any:
        response = self.client.get(path)
        if response.status_code != httpx.codes.OK:
            raise EvaluationError(f"GET {path} returned HTTP {response.status_code}")
        return response.json()

    def post(self, path: str, body: dict[str, Any]) -> httpx.Response:
        return self.client.post(path, headers=self.headers, json=body)


def registry_snapshot(session: AdminSession, prompt_key: str) -> dict[str, Any]:
    """Prompt and runtime configuration state as reported by the admin API."""
    prompts = session.get_json("/api/v1/admin/prompts")
    summary = next((item for item in prompts if item["key"] == prompt_key), None)
    if summary is None:
        raise EvaluationError(f"prompt {prompt_key} was not found")
    versions = session.get_json(f"/api/v1/admin/prompts/{prompt_key}/versions")
    config = session.get_json("/api/v1/admin/runtime-config")
    return {
        "prompt_key": prompt_key,
        "active_version": summary["active_version"],
        "latest_version": summary["latest_version"],
        "versions": [
            {
                "version": item["version"],
                "id": item["id"],
                "status": item["status"],
                "activated_at": item["activated_at"],
                "system_prompt_sha256": sha256_text(item["system_prompt"]),
            }
            for item in sorted(versions, key=lambda item: item["version"])
        ],
        "runtime_config": {
            "version": config["version"],
            "id": config["id"],
            "settings": config["settings"],
        },
    }


def active_state(snapshot: dict[str, Any]) -> dict[str, Any]:
    """The part of a snapshot that evaluating or creating a draft must never change."""
    return {
        "active_version": snapshot["active_version"],
        "active": [item for item in snapshot["versions"] if item["status"] == "active"],
        "runtime_config": snapshot["runtime_config"],
    }


def local_model(ollama_url: str, model: str) -> dict[str, Any]:
    """Version and digest of the local model, read from Ollama's metadata endpoints only."""
    with httpx.Client(base_url=ollama_url, timeout=10, trust_env=False) as client:
        version = client.get("/api/version").json()["version"]
        models = client.get("/api/tags").json()["models"]
    entry = next((item for item in models if item["name"] == model), None)
    if entry is None:
        raise EvaluationError(f"model {model} is not installed in local Ollama")
    return {
        "ollama_version": version,
        "model": model,
        "digest": entry["digest"],
        "remote": "remote_host" in entry,
        "details": entry.get("details", {}),
    }
