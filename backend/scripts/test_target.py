"""Verify run-owned regression storage and service bindings without printing credentials."""

import argparse
import json
import re
import shutil
import subprocess
from functools import lru_cache
from pathlib import Path, PurePosixPath

import httpx
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncConnection

from app.core.config import Settings
from app.db.session import create_db_engine

ROOT = Path(__file__).resolve().parents[2]
COMPOSE_ARGS = (
    "compose",
    "--env-file",
    "backend/scripts/regression.env",
    "-f",
    "docker-compose.yml",
)
RUN_PATTERN = r"[0-9a-f]{24}"
MARKER_SQL = "SELECT run_id FROM regression_guard.owner WHERE singleton"


class TargetError(RuntimeError):
    """The target could not be positively identified."""


def _docker_command(*args: str) -> str:
    executable = shutil.which("docker")
    if not executable:
        raise TargetError("Docker is unavailable.")
    result = subprocess.run(  # noqa: S603  # local Docker, separate arguments, no shell
        [executable, *args], cwd=ROOT, capture_output=True, text=True, timeout=30, check=False
    )
    if result.returncode:
        raise TargetError("Could not verify local Docker resources.")
    return result.stdout.strip()


@lru_cache(maxsize=1)
def local_docker_context() -> str:
    context = _docker_command("context", "show")
    endpoint = _docker_command(
        "context", "inspect", "--format", "{{.Endpoints.docker.Host}}", context
    )
    if not endpoint.startswith(("npipe:////./pipe/", "unix:///")):
        raise TargetError("Only a local Docker socket is supported.")
    return context


def docker(*args: str) -> str:
    return _docker_command("--context", local_docker_context(), *args)


class Target:
    def __init__(self, settings: Settings) -> None:
        run_id = settings.regression_run_id
        if not run_id or not re.fullmatch(RUN_PATTERN, run_id):
            raise TargetError("A verifier-owned regression run is required.")
        self.run_id = run_id
        self.project = f"aiops-regression-{run_id}"
        self.database = f"aiops_run_{run_id}"
        self.settings = settings
        if (
            settings.postgres_db != self.database
            or settings.postgres_user != self.database
            or settings.postgres_host != "127.0.0.1"
        ):
            raise TargetError("Refusing non-run-owned PostgreSQL target.")

    @classmethod
    def load(cls) -> "Target":
        return cls(Settings(_env_file=None))

    def verify_fresh(self) -> None:
        label = f"label=com.docker.compose.project={self.project}"
        for resource in ("container", "volume", "network"):
            flags = ["-a"] if resource == "container" else []
            if docker(resource, "ls", *flags, "-q", "--filter", label):
                raise TargetError("Regression project already exists.")
        names = set(docker("volume", "ls", "--format", "{{.Name}}").splitlines())
        if names & {f"{self.project}_pgdata", f"{self.project}_jaeger_badger"}:
            raise TargetError("Regression volume already exists.")

    def _container(self, service: str) -> str:
        containers = docker(
            "container",
            "ls",
            "-q",
            "--filter",
            f"label=com.docker.compose.project={self.project}",
            "--filter",
            f"label=com.docker.compose.service={service}",
        ).splitlines()
        if len(containers) != 1 or not re.fullmatch(r"[a-f0-9]{12,64}", containers[0]):
            raise TargetError(f"Expected one running regression {service} container.")
        return containers[0]

    def _verify_storage(self, service: str, volume: str, destination: str) -> str:
        container = self._container(service)
        name = f"{self.project}_{volume}"
        mounts = json.loads(docker("container", "inspect", "-f", "{{json .Mounts}}", container))
        if not any(
            mount["Type"] == "volume"
            and mount.get("Name") == name
            and mount["Destination"] == destination
            for mount in mounts
        ):
            raise TargetError(f"Regression {service} is not using its own volume.")
        labels = json.loads(docker("volume", "inspect", "-f", "{{json .Labels}}", name))
        if not labels or (
            labels.get("com.docker.compose.project") != self.project
            or labels.get("com.docker.compose.volume") != volume
        ):
            raise TargetError(f"Regression {service} volume ownership could not be verified.")
        return container

    def postgres(self) -> str:
        return self._verify_storage("postgres", "pgdata", "/var/lib/postgresql")

    def _psql(self, container: str, sql: str) -> str:
        return docker(
            "exec",
            container,
            "psql",
            "-XAt",
            "-v",
            "ON_ERROR_STOP=1",
            "-U",
            self.database,
            "-d",
            self.database,
            "-c",
            sql,
        )

    async def install_marker(self) -> None:
        self.verify_postgres_port()
        engine = create_db_engine(self.settings.database_url)
        try:
            async with engine.begin() as connection:
                if await connection.scalar(text("SELECT current_database()")) != self.database:
                    raise TargetError("PostgreSQL database identity differs from the run.")
                await connection.execute(text("CREATE SCHEMA regression_guard"))
                await connection.execute(
                    text(
                        "CREATE TABLE regression_guard.owner "
                        "(singleton boolean PRIMARY KEY CHECK (singleton), run_id text NOT NULL)"
                    )
                )
                await connection.execute(
                    text("INSERT INTO regression_guard.owner VALUES (true, :run_id)"),
                    {"run_id": self.run_id},
                )
        finally:
            await engine.dispose()

    def verify_postgres_port(self) -> None:
        expected = f"127.0.0.1:{self.settings.postgres_port}"
        if docker("port", self.postgres(), "5432/tcp") != expected:
            raise TargetError("PostgreSQL endpoint is not bound to the run-owned container.")

    def verify_trace_ports(self) -> None:
        store = self._verify_storage("jaeger", "jaeger_badger", str(PurePosixPath("/", "tmp")))
        self._verify_http("jaeger", "16686", self.settings.jaeger_query_url_str, store)
        endpoint = self.settings.otlp_traces_endpoint.removesuffix("/v1/traces")
        self._verify_http("jaeger", "4318", endpoint, store)

    async def verify_connection(self, connection: AsyncConnection) -> None:
        if await connection.scalar(text("SELECT current_database()")) != self.database:
            raise TargetError("PostgreSQL database identity differs from the run.")
        if await connection.scalar(text(MARKER_SQL)) != self.run_id:
            raise TargetError("PostgreSQL connection has no matching run ownership marker.")

    def verify_stack(self, *, jaeger: bool = False) -> None:
        self.verify_marker()
        api = self._container("api")
        for key, expected in (("POSTGRES_DB", self.database), ("POSTGRES_HOST", "postgres")):
            if docker("exec", api, "printenv", key) != expected:
                raise TargetError("API does not serve the run-owned PostgreSQL database.")
        self._verify_http("web", "8080", self.settings.regression_web_url)
        store = self._verify_storage("jaeger", "jaeger_badger", str(PurePosixPath("/", "tmp")))
        if jaeger:
            self._verify_http("jaeger", "16686", self.settings.regression_jaeger_url, store)
            self._verify_http("api", "8000", self.settings.regression_api_url, api)

    def verify_marker(self) -> None:
        if self._psql(self.postgres(), MARKER_SQL) != self.run_id:
            raise TargetError("PostgreSQL container has no matching run ownership marker.")

    def verify_proxy_failure(self) -> None:
        self.verify_marker()
        self._verify_http("web", "8080", self.settings.regression_web_url)
        with httpx.Client(
            base_url=self.settings.regression_web_url, timeout=20, trust_env=False
        ) as client:
            response = client.get("/api/v1/health/ready")
        expected = {
            "error": {
                "code": "proxy_unavailable",
                "message": "The web proxy could not get a response from the API.",
                "trace_id": None,
            },
        }
        if response.status_code != 502 or response.json() != expected:
            raise TargetError("The edge did not return the safe pre-API error contract.")
        print(f"HTTP {response.status_code} {response.text}")

    def _verify_http(self, service: str, port: str, url: str, container: str | None = None) -> None:
        binding = docker("port", container or self._container(service), f"{port}/tcp")
        if not re.fullmatch(r"127\.0\.0\.1:[0-9]+", binding) or f"http://{binding}" != url:
            raise TargetError(f"{service} endpoint is not bound to the run-owned container.")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--jaeger", action="store_true")
    parser.add_argument("--storage-only", action="store_true")
    parser.add_argument("--proxy-unavailable", action="store_true")
    args = parser.parse_args()
    try:
        target = Target.load()
        if args.proxy_unavailable:
            target.verify_proxy_failure()
        elif args.storage_only:
            target.verify_postgres_port()
            target.verify_trace_ports()
            target.verify_marker()
        else:
            target.verify_stack(jaeger=args.jaeger)
        print(f"Verified regression target: {target.project} / {target.database}")
    except TargetError as exc:
        raise SystemExit(str(exc)) from None


if __name__ == "__main__":
    main()
