"""Print name, version and licence of every dependency, tab-separated.

Python (installed distributions): `uv run python scripts/licence_report.py`, or inside the API
container with `docker compose exec -T api python - < backend/scripts/licence_report.py`.
npm (from the lockfile): `uv run python scripts/licence_report.py --npm-lock PATH`.
"""

import argparse
import json
from importlib.metadata import Distribution, distributions
from pathlib import Path


def licence_of(dist: Distribution) -> str:
    metadata = dist.metadata
    expression = metadata.get("License-Expression")
    if expression:
        return str(expression)
    classifiers = [
        classifier.split(" :: ")[-1]
        for classifier in metadata.get_all("Classifier") or []
        if classifier.startswith("License ::")
    ]
    if classifiers:
        return "; ".join(classifiers)
    licence = str(metadata.get("License") or "").strip()
    if licence and "\n" not in licence and len(licence) <= 80:
        return licence
    return "UNKNOWN"


def python_rows() -> list[tuple[str, ...]]:
    return sorted({(d.metadata["Name"].lower(), d.version, licence_of(d)) for d in distributions()})


def npm_rows(lockfile: Path) -> list[tuple[str, ...]]:
    packages = json.loads(lockfile.read_text(encoding="utf-8"))["packages"]
    rows = set()
    for path, entry in packages.items():
        if not path:
            continue
        scope = "dev" if entry.get("dev") else "prod"
        optional = "optional" if entry.get("optional") else ""
        name = path.rsplit("node_modules/", 1)[-1]
        rows.add((name, entry["version"], entry.get("license") or "UNKNOWN", scope, optional))
    return sorted(rows)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--npm-lock", type=Path)
    args = parser.parse_args()
    rows = npm_rows(args.npm_lock) if args.npm_lock else python_rows()
    for row in rows:
        print("\t".join(row).rstrip())


if __name__ == "__main__":
    main()
