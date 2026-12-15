"""Add synthetic accounts with one role bundle each to a running demonstration stack.

The stack is identified only by the launcher's git-ignored `demo-env.json`, so the retained
installation cannot be selected. Passwords are generated here, passed to the API container on
stdin and written only to `demo-accounts.json` beside the launcher file. They are never printed.

Usage (from `backend/`):
    uv run --frozen --no-sync python -m scripts.demo_accounts \
        --credentials <demo-env.json> auditor prompt_manager
"""

import argparse
import json
import os
import re
import secrets
import subprocess
from pathlib import Path
from typing import Any
from uuid import uuid4

from scripts.knowledge_evaluation import Hub, _credentials
from scripts.test_target import RUN_PATTERN, local_docker_context
from scripts.verify_phase2 import BACKEND

DISPLAY = {
    "support_analyst": "Synthetic support analyst",
    "prompt_manager": "Synthetic prompt manager",
    "auditor": "Synthetic auditor",
}


def _project(credentials: Path, env: dict[str, str]) -> str:
    run_id = env.get("REGRESSION_RUN_ID", "")
    project = f"aiops-regression-{run_id}"
    expected = (BACKEND / ".pytest_cache" / project / "demo-env.json").resolve()
    if not re.fullmatch(RUN_PATTERN, run_id) or credentials.resolve() != expected:
        raise SystemExit("Use the launcher's demo-env.json for a disposable demonstration stack.")
    return project


def _api_container(context: str, project: str) -> str:
    names = subprocess.run(  # noqa: S603  # local Docker, separate arguments, no shell
        [
            *("docker", "--context", context, "ps"),
            *("--filter", f"label=com.docker.compose.project={project}"),
            *("--filter", "label=com.docker.compose.service=api"),
            *("--format", "{{.Names}}"),
        ],
        capture_output=True,
        text=True,
        check=True,
        timeout=30,
    ).stdout.split()
    if len(names) != 1:
        raise SystemExit(f"Expected one running API container for {project}.")
    return names[0]


def _write(destination: Path, accounts: list[dict[str, str]]) -> None:
    existing: list[dict[str, str]] = []
    if destination.exists():
        existing = json.loads(destination.read_text(encoding="utf-8"))
    staged = destination.with_suffix(".tmp")
    descriptor = os.open(staged, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(descriptor, "w", encoding="utf-8", newline="\n") as stream:
        json.dump([*existing, *accounts], stream, indent=2)
        stream.write("\n")
    staged.replace(destination)


def add_accounts(credentials: Path, bundles: list[str]) -> None:
    env = _credentials(credentials)
    project = _project(credentials, env)
    container = _api_container(local_docker_context(), project)
    admin = Hub(env["REGRESSION_WEB_URL"], env["E2E_ADMIN_USERNAME"], env["E2E_ADMIN_PASSWORD"])
    created: list[dict[str, str]] = []
    for bundle in bundles:
        username = f"demo-{bundle.replace('_', '-')}-{uuid4().hex[:8]}"
        password = secrets.token_urlsafe(24)
        result = subprocess.run(  # noqa: S603  # local Docker, separate arguments, no shell
            [
                *("docker", "--context", local_docker_context(), "exec", "-i", container),
                *("python", "-m", "app.admin", "create-user", username),
                *("--display-name", DISPLAY[bundle], "--password-stdin"),
            ],
            input=password + "\n",
            capture_output=True,
            text=True,
            check=False,
            timeout=60,
        )
        if result.returncode != 0:
            raise SystemExit(f"Creating the {bundle} account failed (exit {result.returncode}).")
        listed: dict[str, Any] = admin.ok("GET", "/admin/users")
        user = next(u for u in listed["users"] if u["username"] == username)
        admin.ok("PUT", f"/admin/users/{user['id']}/bundles", {"bundles": [bundle]})
        created.append({"role": bundle, "username": username, "password": password})
        print(f"Created {bundle}: {username}")
    destination = credentials.parent / "demo-accounts.json"
    _write(destination, created)
    print(f"Passwords (not printed): {destination}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0] if __doc__ else None)
    parser.add_argument("--credentials", type=Path, required=True)
    parser.add_argument("bundles", nargs="+", choices=sorted(DISPLAY))
    args = parser.parse_args()
    add_accounts(args.credentials, args.bundles)


if __name__ == "__main__":
    main()
