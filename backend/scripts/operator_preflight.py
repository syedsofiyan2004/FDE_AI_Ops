"""Verify an explicitly named local Compose database without reading or printing credentials."""

import argparse
import re
from pathlib import Path

from scripts.test_target import TargetError, docker

NAME = re.compile(r"[a-z][a-z0-9_-]{0,62}")
IDENTITY_SQL = "SELECT current_database()"
EMPTY_SQL = """SELECT count(*) FROM pg_tables WHERE schemaname = 'public'"""
SNAPSHOT_SQL = """
SELECT 'database=' || current_database();
SELECT concat_ws(' ', 'prompt', p.key, v.version, v.id, v.status,
    encode(sha256(convert_to(v.system_prompt, 'UTF8')), 'hex'),
    coalesce(v.activated_at::text, '-'))
FROM prompt_versions v JOIN prompts p ON p.id = v.prompt_id ORDER BY p.key, v.version;
SELECT concat_ws(' ', 'runtime', version, id, is_active, created_at,
    coalesce(restored_from_version::text, '-'),
    encode(sha256(convert_to(settings::text, 'UTF8')), 'hex'))
FROM runtime_config_versions ORDER BY version;
SELECT 'users=' || count(*) FROM users;
SELECT 'role_bundles=' || count(*) FROM user_role_bundles;
SELECT 'sessions=' || count(*) FROM sessions;
SELECT 'sign_in_windows=' || count(*) FROM sign_in_windows;
SELECT 'audit_events=' || count(*) FROM audit_events;
"""


def _container(project: str, service: str) -> str:
    ids = docker(
        "ps",
        "-q",
        "--filter",
        f"label=com.docker.compose.project={project}",
        "--filter",
        f"label=com.docker.compose.service={service}",
    ).splitlines()
    if len(ids) != 1 or not re.fullmatch(r"[a-f0-9]{12,64}", ids[0]):
        raise TargetError(f"Expected one running {service} in the selected project.")
    return ids[0]


def _query(container: str, database: str, sql: str) -> str:
    return docker(
        "exec",
        container,
        "sh",
        "-ec",
        'exec psql -XAtq -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" "$@"',
        "psql",
        "-d",
        database,
        "-c",
        f"BEGIN READ ONLY; {sql}; ROLLBACK;",
    )


def verify(project: str, database: str, purpose: str) -> None:
    if not NAME.fullmatch(project) or not NAME.fullmatch(database):
        raise TargetError("An explicit Compose project and database name are required.")
    postgres = _container(project, "postgres")
    bootstrap = docker("exec", postgres, "printenv", "POSTGRES_DB")
    if purpose == "restore-empty":
        if bootstrap != database or _query(postgres, database, EMPTY_SQL) != "0":
            raise TargetError("Restore refused: database is not the expected empty target.")
        expected = f"{project}_pgdata"
        mount = docker(
            "container",
            "inspect",
            "-f",
            '{{range .Mounts}}{{if eq .Destination "/var/lib/postgresql"}}{{.Name}}{{end}}{{end}}',
            postgres,
        )
        if project in {"aiops-hub", "aiops-handover"} or mount != expected:
            raise TargetError("Restore refused: choose a separate project with its own volume.")
        label = docker(
            "volume", "inspect", "-f", '{{index .Labels "com.docker.compose.project"}}', expected
        )
        if label != project:
            raise TargetError("Restore refused: the volume does not belong to this project.")
    else:
        api = _container(project, "api")
        runtime = docker("exec", api, "printenv", "POSTGRES_DB")
        host = docker("exec", api, "printenv", "POSTGRES_HOST")
        print(f"Project={project} API database={runtime} PostgreSQL bootstrap database={bootstrap}")
        if runtime != database or host != "postgres":
            raise TargetError("The API does not serve the expected database on this project.")
        if purpose == "handover" and (
            database == "aiops_hub_test" or project == "aiops-hub" or bootstrap != database
        ):
            raise TargetError("Handover requires a separate project and a matching customer DB.")
        if purpose == "handover" and docker("exec", api, "printenv", "MODEL_DEPLOYMENT_MODE") != (
            "customer"
        ):
            raise TargetError("Handover requires customer model deployment mode.")
    if _query(postgres, database, IDENTITY_SQL) != database:
        raise TargetError("PostgreSQL database identity differs from the selected database.")
    print(f"Verified {purpose} database={database} project={project}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", required=True)
    parser.add_argument("--expect-db")
    parser.add_argument("--capture", type=Path, help="New capture file for a retained snapshot.")
    parser.add_argument(
        "--purpose",
        required=True,
        choices=(
            "backup",
            "restore-empty",
            "handover",
            "retained-snapshot",
        ),
    )
    args = parser.parse_args()
    try:
        if args.purpose == "retained-snapshot":
            if args.project != "aiops-hub" or args.expect_db is not None:
                raise TargetError("The retained snapshot is limited to the known retained project.")
            postgres = _container(args.project, "postgres")
            snapshot = "\n".join(
                _query(postgres, name, SNAPSHOT_SQL) for name in ("aiops_hub", "aiops_hub_test")
            )
            print(snapshot)
            if args.capture:
                args.capture.parent.mkdir(parents=True, exist_ok=True)
                with args.capture.open("x", encoding="utf-8") as file:
                    file.write(snapshot + "\n")
        else:
            verify(args.project, args.expect_db or "", args.purpose)
    except TargetError as exc:
        raise SystemExit(str(exc)) from None


if __name__ == "__main__":
    main()
