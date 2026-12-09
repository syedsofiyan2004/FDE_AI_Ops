"""Start one disposable, synthetic AI Operations Hub demonstration stack on loopback.

It reuses the verifier's run ownership: a uniquely named Compose project, its own PostgreSQL and
Jaeger volumes, ephemeral loopback ports, distinct credentials and no load of the workstation
`.env`. The retained installation is never selected. The stack is left running so a person can
rehearse and present; this script deletes nothing. Credentials for two synthetic accounts are
written to a git-ignored file under `backend/.pytest_cache/` and are never printed.
"""

import asyncio
import json
import os
import subprocess
from pathlib import Path

from scripts.test_target import TargetError
from scripts.verify_phase2 import BACKEND, GateError, Run

ENV_KEYS = (
    "REGRESSION_RUN_ID",
    "REGRESSION_WEB_URL",
    "REGRESSION_API_URL",
    "REGRESSION_JAEGER_URL",
    "POSTGRES_DB",
    "POSTGRES_USER",
    "POSTGRES_HOST",
    "POSTGRES_PORT",
    "E2E_ADMIN_USERNAME",
    "E2E_ADMIN_PASSWORD",
    "E2E_ANALYST_USERNAME",
    "E2E_ANALYST_PASSWORD",
)


class DemoRun(Run):
    def provision(self, role: str, action: str, display: str) -> None:
        self._create_test_account(role, action, display)

    def start(self) -> Path:
        up = ["up", "-d", "--wait", "--wait-timeout", "180"]
        self.target.verify_fresh()
        self.run("d1-compose-up-storage", [*self.compose, *up, "postgres", "jaeger"])
        self.target.verify_postgres_port()
        asyncio.run(self.target.install_marker())
        self.run(
            "d2-verify-storage",
            [
                *("uv", "run", "--frozen", "--no-sync", "python", "-m", "scripts.test_target"),
                "--storage-only",
            ],
            cwd=BACKEND,
        )
        self.run("d3-build-images", [*self.compose, "build", "api", "web"])
        self.run("d4-compose-up-application", [*self.compose, *up, "--no-build"])
        self.target.verify_stack(jaeger=True)
        self.provision("ADMIN", "bootstrap-admin", "Synthetic administrator")
        self.provision("ANALYST", "create-user", "Synthetic analyst")
        values = {key: self.env[key] for key in ENV_KEYS}
        destination = self.scratch / "demo-env.json"
        descriptor = os.open(destination, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(descriptor, "w", encoding="utf-8") as stream:
            json.dump(values, stream, indent=2)
        return destination


def main() -> None:
    run = DemoRun()
    try:
        destination = run.start()
    except (GateError, TargetError, subprocess.TimeoutExpired) as exc:
        message = f"{exc} Only {run.target.project} may exist; nothing else was touched."
        raise SystemExit(message) from None
    print(f"Demonstration stack: {run.target.project}")
    print(f"Open the AI Operations Hub workspace at {run.env['REGRESSION_WEB_URL']}/admin")
    print(f"Open the reference application at {run.env['REGRESSION_WEB_URL']}/reference")
    print(f"Synthetic administrator: {run.env['E2E_ADMIN_USERNAME']}")
    print(f"Synthetic analyst: {run.env['E2E_ANALYST_USERNAME']}")
    print(f"Credentials and endpoints (not printed): {destination}")
    print("The stack is still running. Removing it needs a separate, scoped approval.")


if __name__ == "__main__":
    main()
