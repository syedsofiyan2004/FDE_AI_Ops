"""Save a candidate business prompt as a new draft version through the prompt management API.

The candidate must contain the source version's IT support policy block verbatim, so the approved
fictional policy is carried over unchanged. The script creates a draft only: it never calls the
publish endpoint, and it fails if the active prompt or runtime configuration changed. The result
is written to a new file under evaluations/results.

    uv run --frozen python ../evaluations/create_draft.py \
        --candidate ../evaluations/prompts/employee-it-support-candidate.txt \
        --source-version 1 --change-note "..." --username <admin> --password-stdin
"""

import argparse
import sys
from pathlib import Path

import httpx
from hub_client import (
    PROMPT_KEY,
    ROOT,
    AdminSession,
    EvaluationError,
    active_state,
    git_commit,
    loopback_url,
    new_output_path,
    read_password,
    registry_snapshot,
    sha256_text,
    utc_now,
    write_json,
)

POLICY_HEADING = "IT support policy:"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--candidate", required=True)
    parser.add_argument("--source-version", required=True, type=int)
    parser.add_argument("--change-note", required=True)
    parser.add_argument("--username", required=True)
    parser.add_argument("--password-stdin", action="store_true", help="Read one line from stdin")
    parser.add_argument("--base-url", default="http://127.0.0.1:8080")
    args = parser.parse_args()
    base_url = loopback_url(args.base_url)
    candidate_path = Path(args.candidate).resolve()
    candidate = candidate_path.read_text(encoding="utf-8").strip()
    password = read_password(args.password_stdin)
    output = new_output_path("draft-creation.json")
    try:
        with AdminSession(base_url, args.username, password, 60) as session:
            before = registry_snapshot(session, PROMPT_KEY)
            versions = session.get_json(f"/api/v1/admin/prompts/{PROMPT_KEY}/versions")
            source = next(
                (item for item in versions if item["version"] == args.source_version), None
            )
            if source is None:
                raise EvaluationError(f"source version {args.source_version} does not exist")
            heading = source["system_prompt"].find(POLICY_HEADING)
            policy = source["system_prompt"][heading:].strip()
            if heading < 0 or policy not in candidate:
                raise EvaluationError("candidate does not contain the source policy verbatim")
            response = session.post(
                f"/api/v1/admin/prompts/{PROMPT_KEY}/versions",
                {
                    "system_prompt": candidate,
                    "change_note": args.change_note,
                    "source_version": args.source_version,
                },
            )
            if response.status_code != httpx.codes.CREATED:
                raise EvaluationError(f"draft creation returned HTTP {response.status_code}")
            created = response.json()
            after = registry_snapshot(session, PROMPT_KEY)
    except (EvaluationError, httpx.HTTPError, KeyError) as exc:
        raise SystemExit(f"Draft creation failed: {type(exc).__name__}: {exc}") from None
    record = {
        "schema_version": 1,
        "created_at": utc_now(),
        "git_commit": git_commit(),
        "candidate_file": candidate_path.relative_to(ROOT).as_posix(),
        "source_version": args.source_version,
        "source_policy_block_sha256": sha256_text(policy),
        "source_policy_block_verbatim_in_candidate": True,
        "change_note": args.change_note,
        "created": {
            "id": created["id"],
            "version": created["version"],
            "status": created["status"],
            "activated_at": created["activated_at"],
            "system_prompt_sha256": sha256_text(created["system_prompt"]),
            "matches_candidate": created["system_prompt"] == candidate,
        },
        "publish_called": False,
        "registry_before": before,
        "registry_after": after,
        "active_state_unchanged": active_state(before) == active_state(after),
    }
    write_json(output, record)
    print(f"Captured {output.relative_to(ROOT).as_posix()}")
    print(
        f"Created version {created['version']} with status {created['status']}; "
        f"active version {after['active_version']}; "
        f"active state unchanged: {record['active_state_unchanged']}"
    )
    if (
        created["status"] != "draft"
        or not record["created"]["matches_candidate"]
        or not record["active_state_unchanged"]
    ):
        sys.exit(1)


if __name__ == "__main__":
    main()
