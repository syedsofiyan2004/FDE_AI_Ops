"""Verify runtime port publication from this project's running handover Compose stack."""

import shutil
import subprocess
from pathlib import Path

from pydantic import BaseModel, Field

ROOT = Path(__file__).resolve().parents[2]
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
    docker = shutil.which("docker")
    if docker is None:
        raise SystemExit("Docker is not available.")
    result = subprocess.run(  # noqa: S603  # fixed, read-only local Compose arguments
        [
            docker,
            "compose",
            "-f",
            "docker-compose.yml",
            "-f",
            "compose.handover.yml",
            "ps",
            "--format",
            "json",
        ],
        cwd=ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=30,
        check=False,
    )
    if result.returncode:
        raise SystemExit("Could not inspect the running Compose project.")
    services = [Service.model_validate_json(line) for line in result.stdout.splitlines() if line]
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


if __name__ == "__main__":
    main()
