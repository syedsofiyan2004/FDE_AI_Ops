"""Run the local gates (Phases 1 to 5); optionally publish a new, immutable evidence capture."""

import argparse
import os
import secrets
import shutil
import subprocess
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

from app.core.config import get_settings
from tests.integration.conftest import TEST_DATABASE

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


class Run:
    def __init__(self) -> None:
        settings = get_settings()
        self.env = os.environ.copy()
        for key in ("E2E_JAEGER_UNAVAILABLE", "E2E_HANDOVER", "JAEGER_QUERY_URL_CONTAINER"):
            self.env.pop(key, None)
        runtime = settings.postgres_app_password
        password = runtime.get_secret_value() if runtime else secrets.token_urlsafe(36)
        self.env["POSTGRES_APP_PASSWORD"] = password
        self.env["POSTGRES_RUNTIME_DB"] = ""
        self.redact = [password]
        if settings.postgres_password is not None:
            self.redact.append(settings.postgres_password.get_secret_value())
        self.scratch = BACKEND / ".pytest_cache" / f"phase2-{uuid4().hex[:12]}"
        self.scratch.mkdir(parents=True)

    def run(
        self,
        label: str,
        argv: list[str],
        *,
        cwd: Path = ROOT,
        stdin: str | None = None,
    ) -> None:
        started = datetime.now(UTC).isoformat(timespec="seconds")
        command = " ".join(argv)
        print(f"{label}: {command}", flush=True)
        exe = shutil.which(argv[0])
        if exe is None:
            raise GateError(f"Missing required executable: {argv[0]}")
        child_env = self.env.copy()
        if argv[0] != "docker" and label not in {
            "12-backend-integration",
            "13-browser-database-clean-migration",
            "17-backend-e2e",
            "23-handover-port-check",
        }:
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
        if result.returncode:
            raise GateError(f"{label} exited with status {result.returncode}")
        (self.scratch / f"{label}.txt").write_text(
            f"$ {command}\n# cwd: {cwd.relative_to(ROOT).as_posix()}\n"
            f"# started (UTC): {started}\n\n{output.rstrip()}\n\n"
            f"# exit code: {result.returncode}\n",
            encoding="utf-8",
        )

    def checks(self) -> None:
        self.run("01-backend-sync", ["uv", "sync", "--frozen"], cwd=BACKEND)
        for label, args in (
            ("02-backend-lint", ["ruff", "check", "."]),
            ("03-backend-format", ["ruff", "format", "--check", "."]),
            ("04-backend-types", ["mypy"]),
            ("05-backend-unit", ["pytest", "tests/unit", "-v"]),
        ):
            self.run(label, ["uv", "run", "--frozen", *args], cwd=BACKEND)
        self.run("06-frontend-install", ["npm", "ci"], cwd=FRONTEND)
        for label, command in (
            ("07-frontend-lint", "lint"),
            ("08-frontend-types", "typecheck"),
            ("09-frontend-unit", "test"),
            ("10-frontend-build", "build"),
        ):
            self.run(label, ["npm", "run", command], cwd=FRONTEND)

        up = ["docker", "compose", "up", "-d", "--wait", "--wait-timeout", "180"]
        self.run("11-compose-up-application", [*up, "--build"])
        self.run(
            "12-backend-integration",
            ["uv", "run", "--frozen", "pytest", "tests/integration", "-v"],
            cwd=BACKEND,
        )
        self.run(
            "13-browser-database-clean-migration",
            [
                "uv",
                "run",
                "--frozen",
                "pytest",
                "-v",
                "tests/integration/test_database.py"
                "::test_migration_downgrades_to_base_and_upgrades_to_head_without_drift",
            ],
            cwd=BACKEND,
        )
        self.env["POSTGRES_RUNTIME_DB"] = TEST_DATABASE
        try:
            self.run("14-compose-up-test-database", [*up, "--no-build"])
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
            self.env["JAEGER_QUERY_URL_CONTAINER"] = UNREACHABLE_TRACE_STORE
            self.run("20-compose-up-trace-store-unreachable", [*up, "--no-build"])
            self.env["E2E_JAEGER_UNAVAILABLE"] = "1"
            self.run("21-frontend-e2e-trace-store-unavailable", ["npm", "run", "e2e"], cwd=FRONTEND)
            self.env.pop("E2E_JAEGER_UNAVAILABLE")
            self.env.pop("JAEGER_QUERY_URL_CONTAINER")
            handover = [
                "docker",
                "compose",
                "-f",
                "docker-compose.yml",
                "-f",
                "compose.handover.yml",
            ]
            self.run("22-compose-up-handover", [*handover, *up[2:], "--no-build"])
            self.run(
                "23-handover-port-check",
                ["uv", "run", "--frozen", "python", "-m", "scripts.verify_handover"],
                cwd=BACKEND,
            )
            self.env["E2E_HANDOVER"] = "1"
            self.run("24-customer-recovery-and-audit", ["npm", "run", "e2e"], cwd=FRONTEND)
            self.run(
                "25-python-licences",
                ["uv", "run", "--frozen", "python", "scripts/licence_report.py"],
                cwd=BACKEND,
            )
        finally:
            self.env["POSTGRES_RUNTIME_DB"] = ""
            for name in ("JAEGER_QUERY_URL_CONTAINER", "E2E_JAEGER_UNAVAILABLE", "E2E_HANDOVER"):
                self.env.pop(name, None)
            self.run("26-compose-restore-application", [*up, "--no-build"])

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
                "docker",
                "compose",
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
        if any((target / path.name).exists() for path in files):
            raise GateError(
                "Existing evidence was not overwritten. Choose a new capture directory."
            )
        target.mkdir(parents=True, exist_ok=True)
        for source in files:
            with source.open("rb") as stream, (target / source.name).open("xb") as captured:
                shutil.copyfileobj(stream, captured)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--evidence-dir", type=Path)
    args = parser.parse_args()
    run = Run()
    try:
        run.checks()
        if args.evidence_dir:
            run.publish(args.evidence_dir.resolve())
    except (GateError, subprocess.TimeoutExpired) as exc:
        raise SystemExit(str(exc)) from None


if __name__ == "__main__":
    main()
