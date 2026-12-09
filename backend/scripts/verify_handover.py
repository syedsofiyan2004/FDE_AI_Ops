"""Verify runtime port publication from this project's running handover Compose stack."""

import argparse
import json

import httpx
from pydantic import BaseModel, Field

from scripts.operator_preflight import verify
from scripts.test_target import COMPOSE_ARGS, Target, docker

REQUIRED = {"api", "jaeger", "postgres", "web"}


class Publisher(BaseModel):
    address: str = Field(alias="URL")
    target: int = Field(alias="TargetPort")
    published: int | None = Field(alias="PublishedPort")


class Service(BaseModel):
    name: str = Field(alias="Service")
    state: str = Field(alias="State")
    publishers: list[Publisher] | None = Field(alias="Publishers")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project")
    parser.add_argument("--expect-db")
    parser.add_argument("--regression", action="store_true")
    args = parser.parse_args()
    compose: tuple[str, ...]
    if args.regression:
        target = Target.load()
        target.verify_stack()
        project = target.project
        compose = COMPOSE_ARGS
    elif args.project and args.expect_db:
        project = args.project
        verify(project, args.expect_db, "handover")
        compose = ("compose", "-f", "docker-compose.yml")
    else:
        parser.error("Provide --project and --expect-db, or use the verifier's --regression run.")
    raw = docker(*compose, "-p", project, "-f", "compose.handover.yml", "ps", "--format", "json")
    rows = (
        json.loads(raw) if raw.startswith("[") else [json.loads(line) for line in raw.splitlines()]
    )
    services = [Service.model_validate(row) for row in rows]
    if not REQUIRED.issubset(service.name for service in services if service.state == "running"):
        raise SystemExit("Not all required handover services are running.")
    web_ports = 0
    for service in services:
        ports = [port for port in service.publishers or [] if port.published]
        for port in ports:
            if service.name != "web" or port.address != "127.0.0.1" or port.target != 8080:
                raise SystemExit(f"Unexpected published port on {service.name}.")
            print(f"web: {port.address}:{port.published} -> {port.target}")
            web_ports += 1
        if not ports:
            print(f"{service.name}: no host ports")
    if web_ports != 1:
        raise SystemExit("Expected one loopback web port.")
    if args.regression:
        with httpx.Client(base_url=target.settings.regression_web_url, trust_env=False) as client:
            ready = client.get("/api/v1/health/ready")
            refused = client.post(
                "/api/v1/assistant/messages", json={"message": "Synthetic smoke."}
            )
        if (
            ready.status_code != 503
            or ready.json()["checks"]["model"] != "failed"
            or refused.status_code != 503
            or refused.json()["error"]["code"] != "ai_model_not_permitted"
        ):
            raise SystemExit("Customer mode did not fail closed with no approved model.")
        reference = refused.json()["error"]["trace_id"]
        print(f"Customer execution correctly blocked; reference={reference}")


if __name__ == "__main__":
    main()
