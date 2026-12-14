"""Start one disposable, synthetic AI Operations Hub demonstration stack on loopback.

It reuses the verifier's run ownership: a uniquely named Compose project, its own PostgreSQL and
Jaeger volumes, ephemeral loopback ports and distinct credentials. The default launch does not
load the workstation `.env`. The opt-in Bedrock trial loads the API key through Settings for the
API container only. The retained installation is never selected. The stack is left running for
rehearsal and presentation; this script deletes nothing. Credentials for two synthetic accounts are
written to a git-ignored file under `backend/.pytest_cache/` and are never printed.
"""

import argparse
import asyncio
import json
import os
import subprocess
from dataclasses import dataclass
from pathlib import Path

from app.core.config import get_settings
from app.modules.ai_engine.policy import bedrock_targets
from scripts.test_target import TargetError
from scripts.verify_phase2 import BACKEND, ROOT, GateError, Run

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


@dataclass(frozen=True)
class BedrockScope:
    """Per-run Bedrock scope. Knowledge egress needs a base, an exact target and a reference."""

    extra_targets: tuple[str, ...] = ()
    knowledge_bases: tuple[str, ...] = ()
    knowledge_targets: tuple[str, ...] = ()
    approval_reference: str = ""

    def validate(self, approved: tuple[str, ...]) -> tuple[str, ...]:
        enabled = tuple(dict.fromkeys((*approved, *self.extra_targets)))
        try:
            targets = {target.id for target in bedrock_targets(enabled)}
        except ValueError:
            raise GateError("Only owner-approved Bedrock targets can be enabled.") from None
        egress = (self.knowledge_bases, self.knowledge_targets, self.approval_reference.strip())
        if any(egress) and not all(egress):
            raise GateError(
                "Knowledge egress needs --knowledge-base, --knowledge-target and "
                "--approval-reference together."
            )
        if not set(self.knowledge_targets) <= targets:
            raise GateError("Knowledge targets must be enabled Bedrock targets.")
        return enabled


class DemoRun(Run):
    def __init__(self, *, bedrock_trial: bool = False, scope: BedrockScope | None = None) -> None:
        super().__init__()
        self.bedrock_trial = bedrock_trial
        self.scope = scope or BedrockScope()

    @property
    def compose(self) -> list[str]:
        args = super().compose
        if self.bedrock_trial:
            args.extend(("-f", str(ROOT / "compose.bedrock-trial.yml")))
        return args

    def provision(self, role: str, action: str, display: str) -> None:
        self._create_test_account(role, action, display)

    def start(self) -> Path:
        settings = get_settings() if self.bedrock_trial else None
        key = settings.bedrock_model_api_key if settings else None
        if self.bedrock_trial and not key:
            raise GateError("The Bedrock trial requires a server-side API key.")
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
        if key:
            credential = key.get_secret_value()
            self.redact.append(credential)
            self.env["AWS_BEARER_TOKEN_BEDROCK"] = credential
        if settings:
            enabled = self.scope.validate(settings.bedrock_approved_profiles)
            self.env["BEDROCK_APPROVED_PROFILES"] = json.dumps(enabled)
            self.env["BEDROCK_KNOWLEDGE_EGRESS"] = json.dumps(self.scope.knowledge_bases)
            self.env["BEDROCK_KNOWLEDGE_TARGETS"] = json.dumps(self.scope.knowledge_targets)
            self.env["BEDROCK_KNOWLEDGE_APPROVAL_REFERENCE"] = self.scope.approval_reference
        try:
            self.run("d4-compose-up-application", [*self.compose, *up, "--no-build"])
        finally:
            for name in (
                "AWS_BEARER_TOKEN_BEDROCK",
                "BEDROCK_APPROVED_PROFILES",
                "BEDROCK_KNOWLEDGE_EGRESS",
                "BEDROCK_KNOWLEDGE_TARGETS",
                "BEDROCK_KNOWLEDGE_APPROVAL_REFERENCE",
            ):
                self.env.pop(name, None)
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
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bedrock-trial", action="store_true", help="Enable the synthetic trial.")
    parser.add_argument(
        "--approve-target",
        action="append",
        default=[],
        help="Enable one more owner-approved Bedrock target for this run (repeatable).",
    )
    parser.add_argument(
        "--knowledge-base",
        action="append",
        default=[],
        help="Synthetic knowledge base whose excerpts Bedrock may receive (repeatable).",
    )
    parser.add_argument(
        "--knowledge-target",
        action="append",
        default=[],
        help="Exact Bedrock target allowed to receive those excerpts (repeatable).",
    )
    parser.add_argument(
        "--approval-reference", default="", help="Reference of the recorded egress approvals."
    )
    args = parser.parse_args()
    scope = BedrockScope(
        extra_targets=tuple(args.approve_target),
        knowledge_bases=tuple(args.knowledge_base),
        knowledge_targets=tuple(args.knowledge_target),
        approval_reference=args.approval_reference,
    )
    if scope != BedrockScope() and not args.bedrock_trial:
        raise SystemExit("Bedrock targets and knowledge egress need --bedrock-trial.")
    run = DemoRun(bedrock_trial=args.bedrock_trial, scope=scope)
    try:
        destination = run.start()
    except (GateError, TargetError, subprocess.TimeoutExpired) as exc:
        message = f"{exc} Only {run.target.project} may exist; nothing else was touched."
        raise SystemExit(message) from None
    print(f"Demonstration stack: {run.target.project}")
    print(f"Open the AI Operations Hub workspace at {run.env['REGRESSION_WEB_URL']}/admin")
    print(f"Open the reference application at {run.env['REGRESSION_WEB_URL']}/reference")
    print(f"Synthetic administrator: {run.env['E2E_ADMIN_USERNAME']}")
    print(f"Synthetic account without a role: {run.env['E2E_ANALYST_USERNAME']}")
    if args.bedrock_trial:
        print("Bedrock credential: configured (value not printed)")
        enabled = scope.validate(get_settings().bedrock_approved_profiles)
        print(f"Bedrock targets enabled: {', '.join(enabled)}")
        if scope.knowledge_bases:
            print(
                f"Knowledge excerpts may reach {', '.join(scope.knowledge_targets)} "
                f"for {', '.join(scope.knowledge_bases)} (reference: {scope.approval_reference})"
            )
        else:
            print("Knowledge egress to Bedrock: denied")
    print(f"Credentials and endpoints (not printed): {destination}")
    print("The stack is still running. Removing it needs a separate, scoped approval.")


if __name__ == "__main__":
    main()
