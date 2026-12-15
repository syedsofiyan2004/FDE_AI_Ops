"""Run the local gates (Phases 1 to 5); optionally publish a new, immutable evidence capture."""

import argparse
import asyncio
import os
import secrets
import shutil
import socket
import subprocess
from contextlib import ExitStack
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

from pydantic import SecretStr

from app.core.config import Settings
from scripts.test_target import COMPOSE_ARGS, Target, TargetError, local_docker_context

ROOT = Path(__file__).resolve().parents[2]
BACKEND, FRONTEND = ROOT / "backend", ROOT / "frontend"
BROWSER_RUNS = {
    "19-frontend-e2e",
    "21-frontend-e2e-trace-store-unavailable",
    "24-customer-recovery-and-audit",
}
# Inside the API container nothing listens here, so trace store queries are refused.
UNREACHABLE_TRACE_STORE = "http://127.0.0.1:9"


class GateError(Exception):
    pass


class ComposeHealthTimeoutError(GateError):
    """Compose did not observe a healthy stack before the wait deadline."""


def _loopback_ports(*keys: str) -> dict[str, str]:
    with ExitStack() as stack:
        sockets = [stack.enter_context(socket.socket()) for _ in keys]
        for sock in sockets:
            sock.bind(("127.0.0.1", 0))
        return {key: str(sock.getsockname()[1]) for key, sock in zip(keys, sockets, strict=True)}


class Run:
    def __init__(self) -> None:
        run_id = uuid4().hex[:24]
        database = f"aiops_run_{run_id}"
        project = f"aiops-regression-{run_id}"
        blocked = (
            "COMPOSE_",
            "POSTGRES_",
            "AUTH_",
            "OLLAMA_",
            "JAEGER_",
            "OTEL_",
            "REGRESSION_",
            "AIOPS_",
            "E2E_",
            "LLM_",
            "ASSISTANT_",
            "APP_ENV",
            "API_PORT",
            "WEB_PORT",
            "MODEL_DEPLOYMENT_MODE",
            "CUSTOMER_MODEL_DIGESTS",
            "HANDOVER_",
            "BEDROCK_",
            "AWS_BEARER_TOKEN_BEDROCK",
            "KNOWLEDGE_",
        )
        self.env = {key: value for key, value in os.environ.items() if not key.startswith(blocked)}
        owner_password, app_password = secrets.token_urlsafe(36), secrets.token_urlsafe(36)
        self.redact = [owner_password, app_password]
        self.env.update(
            _loopback_ports(
                "POSTGRES_HOST_PORT",
                "API_PORT",
                "WEB_PORT",
                "JAEGER_UI_PORT",
                "JAEGER_OTLP_HTTP_PORT",
            )
        )
        web = f"http://127.0.0.1:{self.env['WEB_PORT']}"
        self.env.update(
            REGRESSION_RUN_ID=run_id,
            REGRESSION_WEB_URL=web,
            REGRESSION_JAEGER_URL=f"http://127.0.0.1:{self.env['JAEGER_UI_PORT']}",
            POSTGRES_DB=database,
            POSTGRES_USER=database,
            POSTGRES_HOST="127.0.0.1",
            POSTGRES_PORT=self.env["POSTGRES_HOST_PORT"],
            POSTGRES_PASSWORD=owner_password,
            POSTGRES_APP_PASSWORD=app_password,
            AUTH_ALLOWED_ORIGINS=f'["{web}"]',
            HANDOVER_AUTH_ALLOWED_ORIGINS=f'["{web}"]',
            JAEGER_QUERY_URL=f"http://127.0.0.1:{self.env['JAEGER_UI_PORT']}",
            OTEL_EXPORTER_OTLP_ENDPOINT=f"http://127.0.0.1:{self.env['JAEGER_OTLP_HTTP_PORT']}",
            AIOPS_API_IMAGE=f"{project}-api:local",
            AIOPS_WEB_IMAGE=f"{project}-web:local",
            AIOPS_POSTGRES_IMAGE=f"{project}-postgres:local",
            REGRESSION_API_URL=f"http://127.0.0.1:{self.env['API_PORT']}",
        )
        self.target = Target(
            Settings(
                _env_file=None,
                regression_run_id=run_id,
                regression_web_url=web,
                regression_jaeger_url=self.env["REGRESSION_JAEGER_URL"],
                regression_api_url=self.env["REGRESSION_API_URL"],
                postgres_db=database,
                postgres_user=database,
                postgres_host="127.0.0.1",
                postgres_port=int(self.env["POSTGRES_PORT"]),
                postgres_password=SecretStr(owner_password),
            )
        )
        self.scratch = BACKEND / ".pytest_cache" / project
        self.scratch.mkdir(parents=True)

    @property
    def compose(self) -> list[str]:
        return [
            "docker",
            "--context",
            local_docker_context(),
            *COMPOSE_ARGS,
            "-p",
            self.target.project,
        ]

    def run(
        self,
        label: str,
        argv: list[str],
        *,
        cwd: Path = ROOT,
        stdin: str | None = None,
        database_access: bool = False,
        expected_exit: int = 0,
        required_output: str = "",
    ) -> None:
        started = datetime.now(UTC).isoformat(timespec="seconds")
        command = " ".join(argv)
        print(f"{label}: {command}", flush=True)
        exe = shutil.which(argv[0])
        if exe is None:
            raise GateError(f"Missing required executable: {argv[0]}")
        child_env = self.env.copy()
        if argv[0] != "docker" and not database_access:
            child_env.pop("POSTGRES_APP_PASSWORD", None)
            child_env.pop("POSTGRES_PASSWORD", None)
        if label not in BROWSER_RUNS:
            for role in ("ADMIN", "ANALYST"):
                child_env.pop(f"E2E_{role}_PASSWORD", None)
        result = subprocess.run(  # noqa: S603  # fixed local gate commands, no shell substitution
            [exe, *argv[1:]],
            cwd=cwd,
            env=child_env,
            input=stdin,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=600,
            check=False,
        )
        output = result.stdout
        for value in self.redact:
            if value:
                output = output.replace(value, "<REDACTED>")
        print(output, end="", flush=True)
        with (self.scratch / f"{label}.txt").open("x", encoding="utf-8") as capture:
            capture.write(
                f"$ {command}\n# cwd: {cwd.relative_to(ROOT).as_posix()}\n"
                f"# started (UTC): {started}\n\n{output.rstrip()}\n\n"
                f"# exit code: {result.returncode}\n"
            )
        if result.returncode != expected_exit or required_output not in output:
            if (
                argv[0] == "docker"
                and "--wait" in argv
                and "application not healthy after" in output
            ):
                raise ComposeHealthTimeoutError(f"{label}: Docker Compose health wait expired.")
            raise GateError(f"{label}: unexpected result (exit {result.returncode}).")

    def checks(self, *, stop_after_storage: bool = False) -> None:
        if not stop_after_storage:
            self.static_checks(install=True)

        self.target.verify_fresh()
        up = ["up", "-d", "--wait", "--wait-timeout", "180"]
        self.run("11-compose-up-storage", [*self.compose, *up, "postgres", "jaeger"])
        self.target.verify_postgres_port()
        asyncio.run(self.target.install_marker())
        self.run(
            "11b-verify-storage",
            [
                "uv",
                "run",
                "--frozen",
                "--no-sync",
                "python",
                "-m",
                "scripts.test_target",
                "--storage-only",
            ],
            cwd=BACKEND,
        )
        if stop_after_storage:
            print("Injecting interruption after storage verification; no fixtures or API started.")
            raise KeyboardInterrupt
        self.run(
            "12-backend-integration",
            ["uv", "run", "--frozen", "pytest", "tests/integration", "-v"],
            cwd=BACKEND,
            database_access=True,
        )
        # Integration resets fixture rows. Migrate back to an empty schema before the browser
        # run to ensure the real Compose bootstrap seeds the registry from scratch.
        self.run(
            "13-fresh-browser-schema",
            ["uv", "run", "--frozen", "python", "-m", "scripts.reset_regression_schema"],
            cwd=BACKEND,
            database_access=True,
        )
        # Build the shared API/migration image once; parallel exporters can race on a fresh tag.
        self.run("14a-build-disposable-images", [*self.compose, "build", "api", "web"])
        start = [*self.compose, *up, "--no-build"]
        try:
            self.run("14-compose-up-application", start)
        except ComposeHealthTimeoutError:
            # A slow Docker health update can outlast the first wait. Check this run's
            # storage again and retry the same Compose operation once, without rebuilding.
            self.target.verify_marker()
            self.run("14b-compose-up-application-retry", start)
        self.target.verify_stack(jaeger=True)
        try:
            self._create_test_account("ADMIN", "bootstrap-admin", "Synthetic administrator")
            self._create_test_account("ANALYST", "create-user", "Synthetic analyst")
            evidence = self.scratch.relative_to(ROOT).as_posix()
            self.run(
                "17-backend-e2e",
                [
                    "uv",
                    "run",
                    "--frozen",
                    "pytest",
                    "tests/e2e",
                    "-v",
                    "--evidence-dir",
                    f"../{evidence}",
                ],
                cwd=BACKEND,
                database_access=True,
            )
            self.run(
                "18-demo-workload",
                [
                    "uv",
                    "run",
                    "--frozen",
                    "python",
                    "-m",
                    "scripts.demo_workload",
                    "--base-url",
                    self.env["REGRESSION_WEB_URL"],
                    "--username",
                    self.env["E2E_ADMIN_USERNAME"],
                    "--password-stdin",
                ],
                cwd=BACKEND,
                stdin=self.env["E2E_ADMIN_PASSWORD"] + "\n",
            )
            a = self.scratch / "assistant-browser"
            a.mkdir()
            self.env["E2E_SCREENSHOT_DIR"] = f"../{a.relative_to(ROOT).as_posix()}"
            self.run("19-frontend-e2e", ["npm", "run", "e2e"], cwd=FRONTEND)
            self.target.verify_stack(jaeger=True)
            self.run("19b-stop-disposable-api", [*self.compose, "stop", "api"])
            try:
                self.run(
                    "19c-edge-unavailable-contract",
                    [
                        "uv",
                        "run",
                        "--frozen",
                        "--no-sync",
                        "python",
                        "-m",
                        "scripts.test_target",
                        "--proxy-unavailable",
                    ],
                    cwd=BACKEND,
                )
            finally:
                self.run("19d-restart-disposable-api", [*self.compose, "start", "api"])
            self.env["JAEGER_QUERY_URL_CONTAINER"] = UNREACHABLE_TRACE_STORE
            self.run("20-compose-up-trace-store-unreachable", [*self.compose, *up, "--no-build"])
            self.run("20b-rebind-web", [*self.compose, *up, "--no-deps", "--force-recreate", "web"])
            self.env["E2E_JAEGER_UNAVAILABLE"] = "1"
            self.run("21-frontend-e2e-trace-store-unavailable", ["npm", "run", "e2e"], cwd=FRONTEND)
            self.env.pop("E2E_JAEGER_UNAVAILABLE")
            self.env.pop("JAEGER_QUERY_URL_CONTAINER")
            handover = [*self.compose, "-f", "compose.handover.yml"]
            self.run("22-compose-up-handover", [*handover, *up, "--no-build"])
            self.run("22b-rebind-web", [*handover, *up, "--no-deps", "--force-recreate", "web"])
            self.run(
                "23-handover-port-check",
                [
                    "uv",
                    "run",
                    "--frozen",
                    "python",
                    "-m",
                    "scripts.verify_handover",
                    "--regression",
                ],
                cwd=BACKEND,
                database_access=True,
            )
            # Positive journey tests are synthetic and never grant model deployment approval.
            research = [*handover, "-f", "compose.regression-handover.yml"]
            self.run("23b-synthetic-handover-journeys", [*research, *up, "--no-build"])
            self.run("23c-rebind-web", [*research, *up, "--no-deps", "--force-recreate", "web"])
            self.env["E2E_HANDOVER"] = "1"
            self.run("24-customer-recovery-and-audit", ["npm", "run", "e2e"], cwd=FRONTEND)
            self.run(
                "25-python-licences",
                ["uv", "run", "--frozen", "python", "scripts/licence_report.py"],
                cwd=BACKEND,
            )
        finally:
            print(f"Only {self.target.project} was selected; no retained stack was switched.")

    def static_checks(self, *, install: bool) -> None:
        if install:
            self.run("01-backend-sync", ["uv", "sync", "--frozen"], cwd=BACKEND)
        for label, args in (
            ("02-backend-lint", ["ruff", "check", "."]),
            ("03-backend-format", ["ruff", "format", "--check", "."]),
            ("04-backend-types", ["mypy"]),
            ("05-backend-unit", ["pytest", "tests/unit", "-v"]),
        ):
            self.run(label, ["uv", "run", "--frozen", "--no-sync", *args], cwd=BACKEND)
        if install:
            self.run("06-frontend-install", ["npm", "ci"], cwd=FRONTEND)
        for label, command in (
            ("07-frontend-lint", "lint"),
            ("08-frontend-types", "typecheck"),
            ("09-frontend-unit", "test"),
        ):
            self.run(label, ["npm", "run", command], cwd=FRONTEND)
        if install:
            self.run("10-frontend-build", ["npm", "run", "build"], cwd=FRONTEND)

    def wrong_target_check(self) -> None:
        # Do not use any existing name, credentials or running database for the negative probe.
        self.env["POSTGRES_DB"] = self.target.database + "_wrong"
        try:
            self.run(
                "wrong-target-refused",
                [
                    "uv",
                    "run",
                    "--frozen",
                    "--no-sync",
                    "pytest",
                    "tests/integration/test_database.py::test_seed_is_idempotent",
                    "tests/integration/test_database.py"
                    "::test_migration_downgrades_to_base_and_upgrades_to_head_without_drift",
                    "-q",
                ],
                cwd=BACKEND,
                expected_exit=1,
                required_output="Refusing non-run-owned PostgreSQL target.",
            )
        finally:
            self.env["POSTGRES_DB"] = self.target.database

    def _create_test_account(self, role: str, action: str, display: str) -> None:
        username = f"phase2-{role.lower()}-{uuid4().hex[:8]}"
        password = secrets.token_urlsafe(24)
        self.env[f"E2E_{role}_USERNAME"] = username
        self.env[f"E2E_{role}_PASSWORD"] = password
        self.redact.append(password)
        ordinal = "15" if role == "ADMIN" else "16"
        self.run(
            f"{ordinal}-provision-synthetic-{role.lower()}",
            [
                *self.compose,
                "exec",
                "-T",
                "api",
                "python",
                "-m",
                "app.admin",
                action,
                username,
                "--display-name",
                display,
                "--password-stdin",
            ],
            stdin=password + "\n",
        )

    def publish(self, target: Path) -> None:
        files = [path for path in self.scratch.rglob("*") if path.is_file()]
        if target.exists():
            raise GateError(
                "Existing evidence was not overwritten. Choose a new capture directory."
            )
        target.mkdir(parents=True)
        for source in files:
            dest = target / source.relative_to(self.scratch)
            dest.parent.mkdir(parents=True, exist_ok=True)
            with source.open("rb") as stream, dest.open("xb") as captured:
                shutil.copyfileobj(stream, captured)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--evidence-dir", type=Path)
    modes = parser.add_mutually_exclusive_group(required=True)
    modes.add_argument("--run-disposable", action="store_true")
    modes.add_argument("--static-only", action="store_true")
    modes.add_argument("--wrong-target-only", action="store_true")
    parser.add_argument("--stop-after-storage", action="store_true")
    args = parser.parse_args()
    if args.stop_after_storage and not args.run_disposable:
        parser.error("--stop-after-storage requires --run-disposable.")
    run = Run()
    try:
        if args.static_only:
            run.static_checks(install=False)
        elif args.wrong_target_only:
            run.wrong_target_check()
        else:
            run.checks(stop_after_storage=args.stop_after_storage)
    except (GateError, TargetError, subprocess.TimeoutExpired) as exc:
        raise SystemExit(str(exc)) from None
    except KeyboardInterrupt:
        print(f"Interrupted; only disposable project {run.target.project} may remain.")
        raise SystemExit(130) from None
    finally:
        if args.evidence_dir:
            run.publish(args.evidence_dir.resolve())


if __name__ == "__main__":
    main()
