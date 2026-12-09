"""Measure both frozen development prompts against the isolated runtime model.

The default mode never changes configuration. The explicit isolated-trial mode uses the existing
admin API to select the approved 3B model temporarily and restore the original settings.
"""

import argparse
import ctypes
import json
import threading
from argparse import Namespace
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any, TypedDict

import httpx
from hub_client import (
    PROMPT_KEY,
    RESULTS,
    ROOT,
    AdminSession,
    load_json,
    local_model,
    new_output_path,
    read_password,
    registry_snapshot,
    sha256_file,
    utc_now,
    write_json,
)
from run_evaluation import run

WEB = "http://127.0.0.1:8080"
OLLAMA = "http://127.0.0.1:11434"
CASES = ROOT / "evaluations/evaluation_cases.json"
CONFIG = "/api/v1/admin/runtime-config"
CONTROL = "qwen2.5:1.5b"
RESEARCH_MODEL = "qwen2.5:3b-instruct-q4_K_M"
RESEARCH_DIGEST_PREFIX = "357c53fb659c"
REFERENCE = {
    1: RESULTS / "20261208T192426Z-baseline-v1/run.json",
    3: RESULTS / "20261209T043836Z-draft-v3/run.json",
}


class RunRecord(TypedDict):
    directory: str
    checks: dict[str, bool]


class MemoryStatus(ctypes.Structure):
    _fields_ = [
        ("length", ctypes.c_uint32),
        ("load_percent", ctypes.c_uint32),
        ("total_physical", ctypes.c_uint64),
        ("available_physical", ctypes.c_uint64),
        ("total_page_file", ctypes.c_uint64),
        ("available_page_file", ctypes.c_uint64),
        ("total_virtual", ctypes.c_uint64),
        ("available_virtual", ctypes.c_uint64),
        ("available_extended_virtual", ctypes.c_uint64),
    ]
    length: int
    available_physical: int
    total_physical: int


def windows_memory() -> dict[str, int]:
    state = MemoryStatus()
    state.length = ctypes.sizeof(state)
    if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(state)):
        raise ctypes.WinError()
    return {
        "physical_total_bytes": state.total_physical,
        "available_bytes": state.available_physical,
    }


def measure_memory(path: Path, stop: threading.Event) -> None:
    with (
        httpx.Client(base_url=OLLAMA, timeout=3, trust_env=False) as client,
        path.open("x", encoding="utf-8", newline="\n") as out,
    ):
        while True:
            row: dict[str, Any] = {"sampled_at": utc_now()}
            try:
                row.update(windows_memory())
                reply = client.get("/api/ps")
                reply.raise_for_status()
                row["resident_models"] = [
                    {
                        k: item.get(k)
                        for k in ("name", "digest", "size", "size_vram", "context_length")
                    }
                    for item in reply.json()["models"]
                ]
            except (httpx.HTTPError, OSError, ValueError, KeyError) as exc:
                row["sampling_error"] = type(exc).__name__
            out.write(json.dumps(row) + "\n")
            out.flush()
            if stop.wait(1):
                break


@contextmanager
def memory_log(path: Path) -> Iterator[None]:
    stop = threading.Event()
    worker = threading.Thread(target=measure_memory, args=(path, stop))
    worker.start()
    try:
        yield
    finally:
        stop.set()
        worker.join()


def configuration_matches(snapshot: dict[str, Any], references: dict[int, Any], model: str) -> bool:
    actual = snapshot["runtime_config"]["settings"]
    expected = references[1]["registry_before"]["runtime_config"]["settings"] | {"model": model}
    live = {entry["version"]: entry for entry in snapshot["versions"]}
    return (
        actual == expected
        and snapshot["active_version"] == 1
        and all(
            v in live
            and live[v]["id"] == old["prompt"]["id"]
            and live[v]["status"] == old["prompt"]["status_at_start"]
            and live[v]["system_prompt_sha256"] == old["prompt"]["system_prompt_sha256"]
            for v, old in references.items()
        )
    )


def compare_active_model(args: Namespace, password: str) -> None:
    references = {v: load_json(path) for v, path in REFERENCE.items()}
    digest = sha256_file(CASES)
    if any(digest != old["cases_sha256"] for old in references.values()):
        raise SystemExit("Development case file differs from the original capture.")
    with AdminSession(WEB, args.username, password, 30) as session:
        before = registry_snapshot(session, PROMPT_KEY)
    model = local_model(OLLAMA, args.model)
    if model["remote"] or not model["digest"].startswith(args.digest_prefix):
        raise SystemExit("Local model digest mismatch.")
    if not configuration_matches(before, references, args.model):
        raise SystemExit("Prompt or runtime settings differ from the frozen comparison contract.")
    version = before["runtime_config"]["version"]
    settings = before["runtime_config"]["settings"]
    out = new_output_path(f"model-comparison-{args.label}")
    out.mkdir()
    write_json(out / "before.json", {"registry": before, "model": model, "started_at": utc_now()})
    print(f"Memory and comparison manifest: {out.relative_to(ROOT).as_posix()}", flush=True)
    runs: list[RunRecord] = []
    with memory_log(out / "memory.jsonl"):
        for prompt_version in args.prompt_order:
            run_args = Namespace(
                cases=CASES,
                label=f"model-{args.label}-prompt-v{prompt_version}",
                prompt_version=prompt_version,
                base_url=WEB,
                ollama_url=OLLAMA,
                username=args.username,
            )
            path, capture = run(run_args, password, require_warm_up=args.isolated_trial)
            rows = capture["results"]
            ids = {row.get("trace_id") for row in rows}
            config = {"version": version, "settings": settings}
            checks = {
                "registry_unchanged": capture["registry_before"]
                == capture["registry_after"]
                == before,
                "model_matched": capture["local_model"] == model,
                "all_cases_attempted": len(rows) == 30,
                "all_traces_verified": None not in ids
                and len(ids) == len(rows)
                and all(row.get("trace", {}).get("matches_response") for row in rows),
                "successful_responses_used_expected_settings": all(
                    row.get("configuration") == config
                    and row.get("prompt") == {"key": PROMPT_KEY, "version": prompt_version}
                    and row.get("model") == model["model"]
                    for row in rows
                    if row["http_status"] == 200
                ),
            }
            runs.append({"directory": path.relative_to(ROOT).as_posix(), "checks": checks})
            print(f"{path.name}: {checks}", flush=True)
            if not rows:
                break
    with AdminSession(WEB, args.username, password, 30) as session:
        after = registry_snapshot(session, PROMPT_KEY)
    unchanged = after == before and local_model(OLLAMA, args.model) == model
    write_json(
        out / "after.json",
        {"registry": after, "unchanged": unchanged, "runs": runs, "finished_at": utc_now()},
    )
    if not unchanged or not all(all(entry["checks"].values()) for entry in runs):
        raise SystemExit("Comparison integrity failed; inspect captured evidence.")


def restore_trial(
    args: Namespace,
    password: str,
    out: Path,
    before: dict[str, Any],
    note: str,
    trial_settings: dict[str, Any],
) -> None:
    original = before["runtime_config"]
    with AdminSession(WEB, args.username, password, 30) as session:
        current = session.get_json(CONFIG)
        if current["id"] != original["id"]:
            if current["change_note"] != note or current["settings"] != trial_settings:
                raise SystemExit("Runtime changed externally; refusing to overwrite it.")
            response = session.post(
                f"{CONFIG}/versions/{original['version']}/restore",
                {
                    "expected_version": current["version"],
                    "change_note": f"{note} — restore original settings",
                },
            )
            if response.status_code != 201:
                raise SystemExit(f"Restore returned HTTP {response.status_code}; inspect runtime.")
        final = registry_snapshot(session, PROMPT_KEY)
        restored = session.get_json(CONFIG)
    checks = {
        "original_settings_active": restored["is_active"]
        and restored["settings"] == original["settings"]
        and (
            restored["id"] == original["id"]
            or restored["restored_from_version"] == original["version"]
        ),
        "prompt_registry_unchanged": all(
            before[k] == final[k] for k in ("active_version", "latest_version", "versions")
        ),
    }
    write_json(out / "restored.json", {"registry": final, "checks": checks})
    print(f"Restoration verification: {checks}", flush=True)
    if not all(checks.values()):
        raise SystemExit("The isolated runtime or prompt registry did not restore as expected.")


def run_isolated_trial(args: Namespace, password: str) -> None:
    references = {v: load_json(path) for v, path in REFERENCE.items()}
    candidate = local_model(OLLAMA, RESEARCH_MODEL)
    if (
        candidate["remote"]
        or not candidate["digest"].startswith(RESEARCH_DIGEST_PREFIX)
        or not candidate["digest"].startswith(args.digest_prefix)
    ):
        raise SystemExit(
            "The approved local 3B artifact is not installed with the expected digest."
        )
    with AdminSession(WEB, args.username, password, 30) as session:
        before = registry_snapshot(session, PROMPT_KEY)
        if not configuration_matches(before, references, CONTROL):
            raise SystemExit(
                "Isolation guard failed: expected the frozen test registry and settings."
            )
        models = session.get_json("/api/v1/admin/models")
        if RESEARCH_MODEL not in models["models"]:
            raise SystemExit("Application does not recognize the research model as eligible.")
    original = before["runtime_config"]
    settings = original["settings"] | {"model": RESEARCH_MODEL}
    out = new_output_path("isolated-model-switch")
    out.mkdir()
    note = f"Approved local model evaluation: {out.name}"
    write_json(
        out / "before.json",
        {
            "registry": before,
            "candidate": candidate,
            "change_note": note,
            "host_memory": windows_memory(),
        },
    )
    try:
        with AdminSession(WEB, args.username, password, 30) as session:
            response = session.post(
                CONFIG,
                {
                    "settings": settings,
                    "change_note": note,
                    "expected_version": original["version"],
                },
            )
            if response.status_code != 201:
                raise SystemExit(f"Isolated model switch returned HTTP {response.status_code}.")
            switched = registry_snapshot(session, PROMPT_KEY)
        write_json(out / "switched.json", switched)
        print(f"Isolated switch evidence: {out.relative_to(ROOT).as_posix()}", flush=True)
        compare_active_model(args, password)
    finally:
        restore_trial(args, password, out, before, note, settings)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", required=True)
    parser.add_argument("--digest-prefix", required=True)
    parser.add_argument("--label", choices=("1p5b", "3b"), required=True)
    parser.add_argument("--prompt-order", nargs=2, type=int, default=[1, 3])
    parser.add_argument("--username", required=True)
    parser.add_argument("--password-stdin", action="store_true")
    parser.add_argument("--isolated-trial", action="store_true")
    args = parser.parse_args()
    if sorted(args.prompt_order) != [1, 3] or len(args.digest_prefix) < 12:
        parser.error("Use each frozen version once and supply at least 12 hex digest characters.")
    if args.isolated_trial and (args.model, args.label) != (RESEARCH_MODEL, "3b"):
        parser.error("Isolated-trial mode is only for the approved 3B model.")
    password = read_password(args.password_stdin)
    if args.isolated_trial:
        run_isolated_trial(args, password)
    else:
        compare_active_model(args, password)


if __name__ == "__main__":
    main()
