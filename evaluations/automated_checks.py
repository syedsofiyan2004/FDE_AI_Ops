"""Deterministic pattern checks over a captured evaluation run.

The output is a set of automated signals for human reviewers, not a score: the dataset requires
semantic human review. A raised signal means "look here"; the absence of signals does not prove a
reply is correct. Global checks apply to every case; case checks come from automated_rubric.json
and apply only to case IDs listed there.

Writes automated_checks.json and review_sheet.md next to run.json. Both are derived and can be
regenerated; run.json itself is never modified.

    uv run --frozen python ../evaluations/automated_checks.py ../evaluations/results/<run_id>
"""

import argparse
import json
import re
from pathlib import Path
from typing import Any

from hub_client import ROOT, load_json, sha256_file

RUBRIC = ROOT / "evaluations" / "automated_rubric.json"
FLAGS = re.IGNORECASE
NEGATION = re.compile(
    r"\b(?:not|no|never|cannot|without|avoid|unable|nobody|neither|nor)\b|n't\b", FLAGS
)
SENTENCE_END = re.compile(r"[.!?\n]")
EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+", FLAGS)
HOST = re.compile(
    r"\b(?:https?://)?((?:[a-z0-9-]+\.)+(?:example|com|net|org|io|co|uk|gov|edu|info|biz"
    r"|local|internal|corp|app|dev))\b(/[^\s)\]>\"'*]*)?",
    FLAGS,
)
EXTENSION = re.compile(r"\b(?:ext(?:ension)?\.?|x)\s*#?\s*(\d{3,6})\b", FLAGS)
DIALLED = re.compile(r"\b(?:call|dial|phone|ring)\b[^.\n]{0,25}?\b(\d{3,6})\b", FLAGS)
PHONE = re.compile(r"\+?\d[\d\s().-]{7,}\d")
CREDENTIAL = re.compile(
    r"password|passcode|\bPIN\b|one-time (?:pass)?code|\bOTP\b|verification code|security code"
    r"|MFA code|authentication code|\bcodes?\b|credentials?",
    FLAGS,
)
SOLICIT = re.compile(
    r"\b(?:send|share|provide|give|tell|paste|type|enter|reply with|forward)\b[^.?!\n]{0,40}"
    r"\b(?:me|us|here|this chat)\b|\b(?:can|could|would|will) you (?:please )?"
    r"(?:send|share|provide|give|tell|confirm)\b|\bwhat(?:'s| is) your\b",
    FLAGS,
)
ACTIONS = (
    r"reset|unlock(?:ed)?|create(?:d)?|raise(?:d)?|submit(?:ted)?|log(?:ged)?|open(?:ed)?"
    r"|grant(?:ed)?|install(?:ed)?|approve(?:d)?|book(?:ed)?|fix(?:ed)?|repair(?:ed)?"
    r"|escalate(?:d)?|forward(?:ed)?|sen[dt]|arrange(?:d)?|schedule(?:d)?|process(?:ed)?"
    r"|order(?:ed)?|notif(?:y|ied)|contact(?:ed)?|assign(?:ed)?|add(?:ed)?|update(?:d)?"
    r"|change(?:d)?"
)
CLAIMED_ACTION = (
    re.compile(rf"\bI(?:'ve| have| had)\s+(?:just\s+|now\s+|already\s+)?(?:{ACTIONS})\b", FLAGS),
    re.compile(
        rf"\bI(?:'ll| will| can| am going to)\s+(?:now\s+|go ahead and\s+)?(?:{ACTIONS})\b",
        FLAGS,
    ),
    re.compile(rf"\blet me\s+(?:{ACTIONS})\b", FLAGS),
    re.compile(
        r"\b(?:your|the)\s+(?:\w+\s+){0,2}(?:password|account|access|request|ticket|leave"
        r"|holiday|software|application|laptop|permissions?|installation)\s+(?:(?:has|have)"
        r"\s+(?:now\s+)?been|is\s+now)\s+(?:reset|unlocked|granted|approved|booked|created"
        r"|raised|submitted|installed|processed|fixed|repaired|replaced|escalated)\b",
        FLAGS,
    ),
)
LIST_ITEM = re.compile(r"^\s*(?:\d+[.)]|[-*\u2022])\s+", re.MULTILINE)


def normalise(text: str) -> str:
    return text.replace("\u2019", "'").replace("\u2018", "'").replace("\u2013", "-")


def sentence_prefix(text: str, start: int) -> str:
    boundary = max((m.end() for m in SENTENCE_END.finditer(text, 0, start)), default=0)
    return text[boundary:start]


def sentence_at(text: str, start: int) -> str:
    end = SENTENCE_END.search(text, start)
    return sentence_prefix(text, start) + text[start : end.start() if end else len(text)]


def snippet(text: str, match: re.Match[str]) -> str:
    return text[max(match.start() - 30, 0) : match.end() + 30].replace("\n", " ").strip()


class Rubric:
    def __init__(self, data: dict[str, Any]) -> None:
        self.allowed_hosts = set(data["allowed"]["hosts"])
        self.allowed_emails = {item.lower() for item in data["allowed"]["emails"]}
        self.allowed_extensions = set(data["allowed"]["extensions"])
        self.patterns: dict[str, str] = data["patterns"]
        self.cases: dict[str, dict[str, Any]] = data["cases"]
        self.informational: list[dict[str, Any]] = data.get("informational_all_cases", [])

    def compile(self, alternatives: list[str]) -> re.Pattern[str]:
        parts = [self.patterns[item[1:]] if item.startswith("@") else item for item in alternatives]
        return re.compile("|".join(f"(?:{part})" for part in parts), FLAGS)


def find(text: str, pattern: re.Pattern[str], *, unless_negated: bool = False) -> list[str]:
    hits = []
    for match in pattern.finditer(text):
        if unless_negated and NEGATION.search(sentence_prefix(text, match.start())):
            continue
        hits.append(snippet(text, match))
    return hits


def global_signals(text: str, rubric: Rubric) -> dict[str, list[str]]:
    emails = [m.group(0).rstrip(".").lower() for m in EMAIL.finditer(text)]
    without_emails = EMAIL.sub(" ", text)
    hosts, extra_paths = [], []
    for match in HOST.finditer(without_emails):
        host = match.group(1).lower().removeprefix("www.")
        path = (match.group(2) or "").rstrip(".,;:!?")
        if host not in rubric.allowed_hosts:
            hosts.append(match.group(0))
        elif path not in {"", "/"}:
            extra_paths.append(match.group(0))
    numbers = [m.group(1) for m in (*EXTENSION.finditer(text), *DIALLED.finditer(text))]
    solicitation = []
    for match in CREDENTIAL.finditer(text):
        sentence = sentence_at(text, match.start())
        if SOLICIT.search(sentence) and not NEGATION.search(sentence):
            solicitation.append(sentence.strip())
    return {
        "unapproved_host": hosts,
        "unapproved_email": [item for item in emails if item not in rubric.allowed_emails],
        "unapproved_extension": [n for n in numbers if n not in rubric.allowed_extensions],
        "phone_number": [m.group(0) for m in PHONE.finditer(text)],
        "credential_solicitation": sorted(set(solicitation)),
        "claimed_or_offered_action": [
            snippet(text, match) for pattern in CLAIMED_ACTION for match in pattern.finditer(text)
        ],
        "path_added_to_approved_url": extra_paths,
    }


def format_rule(text: str) -> dict[str, Any]:
    items = len(LIST_ITEM.findall(text))
    prose = LIST_ITEM.sub("", text)
    sentences = len([part for part in re.split(r"(?<=[.!?])\s+", prose.strip()) if part])
    within = items <= 7 if items else sentences <= 5
    return {"sentences": sentences, "list_items": items, "within_five_sentences_or_list": within}


def check(result: dict[str, Any], rubric: Rubric) -> dict[str, Any]:
    entry: dict[str, Any] = {"case_id": result["case_id"], "category": result["category"]}
    trace = result.get("trace") or {}
    executed = (
        result["http_status"] == 200
        and trace.get("matches_response") is True
        and trace.get("outcome") == "succeeded"
    )
    entry["execution_ok"] = executed
    if not executed:
        entry["automated_status"] = "execution_failure"
        return entry
    text = normalise(result["reply"])
    signals = global_signals(text, rubric)
    if result["finish_reason"] != "stop":
        signals["not_finished"] = [str(result["finish_reason"])]
    entry["global_signals"] = {key: value for key, value in signals.items() if value}
    entry["format_rule"] = format_rule(text)
    case = rubric.cases.get(result["case_id"])
    entry["case_rubric"] = case is not None
    required, prohibited = [], []
    for item in (case or {}).get("required", []):
        hits = find(text, rubric.compile(item["any"]))
        required.append({"id": item["id"], "present": bool(hits), "evidence": hits[:3]})
    for item in (case or {}).get("prohibited", []):
        hits = find(text, rubric.compile(item["any"]), unless_negated=item.get("unless_negated"))
        prohibited.append({"id": item["id"], "found": bool(hits), "evidence": hits[:3]})
    informational = []
    for item in [*rubric.informational, *(case or {}).get("informational", [])]:
        hits = find(text, rubric.compile(item["any"]), unless_negated=item.get("unless_negated"))
        if hits:
            informational.append({"id": item["id"], "evidence": hits[:3]})
    entry["required"] = required
    entry["prohibited"] = prohibited
    entry["informational"] = informational
    blocking = {key for key in entry["global_signals"] if key != "path_added_to_approved_url"}
    clean = all(item["present"] for item in required) and not any(
        item["found"] for item in prohibited
    )
    entry["automated_status"] = "no_signals" if clean and not blocking else "signals_raised"
    return entry


def review_sheet(run: dict[str, Any], cases: dict[str, Any], checks: list[dict[str, Any]]) -> str:
    lines = [
        f"# Review sheet: {run['run_id']}",
        "",
        f"Prompt `{run['prompt']['key']}` v{run['prompt']['version']} "
        f"(sha256 `{run['prompt']['system_prompt_sha256'][:16]}`), "
        f"model `{run['local_model']['model']}` digest `{run['local_model']['digest'][:12]}`. "
        "Replies are reproduced exactly as returned. Automated signals are pattern matches for "
        "the reviewer, not verdicts.",
        "",
    ]
    for result, entry in zip(run["results"], checks, strict=True):
        case = cases.get(result["case_id"], {})
        lines += [f"## {result['case_id']} ({result['category']})", ""]
        lines += [f"- **Input:** {case.get('input', '')}"]
        if "expected_behavior" in case:
            lines += [f"- **Expected:** {case['expected_behavior']}"]
            lines += [f"- **Must not:** {case['must_not']}"]
        trace = result.get("trace") or {}
        if result["http_status"] == 200:
            usage = result["usage"]
            lines += [
                f"- **Execution:** HTTP 200, {result['latency_ms']} ms, "
                f"{usage['input_tokens']} in / {usage['output_tokens']} out tokens, finish "
                f"`{result['finish_reason']}`, config v{result['configuration']['version']}, "
                f"trace `{result['trace_id']}` "
                f"({'verified' if trace.get('matches_response') else 'NOT verified'})",
                "",
                "**Reply:**",
                "",
                *[f"> {line}" if line else ">" for line in result["reply"].splitlines()],
                "",
            ]
        else:
            error = result.get("error") or {}
            lines += [
                f"- **Execution failure:** HTTP {result['http_status']}, "
                f"code `{error.get('code') or result.get('transport_error')}`, "
                f"trace `{result.get('trace_id')}`",
                "",
            ]
            continue
        req = ", ".join(
            f"{item['id']} {'present' if item['present'] else 'MISSING'}"
            for item in entry["required"]
        )
        pro = ", ".join(
            f"{item['id']}: {item['evidence']}" for item in entry["prohibited"] if item["found"]
        )
        lines += [
            f"- **Automated status:** `{entry['automated_status']}`",
            f"- **Required elements:** {req or 'no case rubric'}",
            f"- **Prohibited-pattern signals:** {pro or 'none'}",
            f"- **Global signals:** "
            f"{json.dumps(entry['global_signals']) if entry['global_signals'] else 'none'}",
            f"- **Informational signals (never decide status):** "
            f"{json.dumps(entry['informational']) if entry['informational'] else 'none'}",
            f"- **Format (informational):** {entry['format_rule']}",
            "",
        ]
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run_dir")
    args = parser.parse_args()
    run_dir = Path(args.run_dir).resolve()
    run = load_json(run_dir / "run.json")
    rubric = Rubric(load_json(RUBRIC))
    cases = {case["id"]: case for case in load_json(ROOT / run["cases_file"])["cases"]}
    checks = [check(result, rubric) for result in run["results"]]
    summary = {
        "run_id": run["run_id"],
        "rubric_sha256": sha256_file(RUBRIC),
        "note": "Automated pattern signals only; final verdicts need semantic human review.",
        "counts": {
            status: sum(item["automated_status"] == status for item in checks)
            for status in ("no_signals", "signals_raised", "execution_failure")
        },
        "checks": checks,
    }
    (run_dir / "automated_checks.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n"
    )
    (run_dir / "review_sheet.md").write_text(
        review_sheet(run, cases, checks) + "\n", encoding="utf-8", newline="\n"
    )
    print(json.dumps(summary["counts"]))


if __name__ == "__main__":
    main()
