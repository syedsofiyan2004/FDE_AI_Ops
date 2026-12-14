"""Read-only Amazon Bedrock catalog and availability discovery for the approved trial region.

Operator tool for choosing candidate targets; it never approves anything. It calls three metadata
operations in `ap-south-1` (ListFoundationModels, ListInferenceProfiles and
GetFoundationModelAvailability) and never invokes a model, so no inference is charged. The API key
is loaded through `app.core.config` inside this process and is never printed, logged or written.
Only model metadata is written to a new file under the git-ignored `backend/.pytest_cache/`.

Usage (from `backend/`):
    uv run --frozen --no-sync python -m scripts.bedrock_discovery --output <name>.json
"""

import argparse
import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from urllib.parse import quote

import httpx

from app.core.config import get_settings
from app.modules.ai_engine.policy import BEDROCK_REGION
from scripts.verify_phase2 import BACKEND

CONTROL_PLANE = f"https://bedrock.{BEDROCK_REGION}.amazonaws.com"
SCRATCH = BACKEND / ".pytest_cache" / "bedrock-discovery"


def _get(client: httpx.Client, path: str, params: dict[str, str] | None = None) -> Any:
    response = client.get(f"{CONTROL_PLANE}{path}", params=params)
    if response.status_code != 200:
        error_type = response.headers.get("x-amzn-errortype", "").split(":", 1)[0]
        raise SystemExit(
            f"GET {path.split('/')[1]} failed: HTTP {response.status_code} {error_type}"
        )
    return response.json()


def _profiles(client: httpx.Client) -> list[dict[str, Any]]:
    profiles: list[dict[str, Any]] = []
    token: str | None = None
    for _ in range(20):
        params = {"type": "SYSTEM_DEFINED", "maxResults": "100"}
        if token:
            params["nextToken"] = token
        page = _get(client, "/inference-profiles", params)
        for item in page.get("inferenceProfileSummaries", []):
            profiles.append(
                {
                    "id": item.get("inferenceProfileId"),
                    "name": item.get("inferenceProfileName"),
                    "status": item.get("status"),
                    "routes_to_regions": sorted(
                        {
                            str(model.get("modelArn", "")).split(":")[3]
                            for model in item.get("models", [])
                            if str(model.get("modelArn", "")).count(":") >= 3
                        }
                    ),
                }
            )
        token = page.get("nextToken")
        if not token:
            break
    return profiles


def discover(output: Path) -> None:
    key = get_settings().bedrock_model_api_key
    if key is None:
        raise SystemExit("No Bedrock API key is configured for this workstation.")
    destination = SCRATCH / output.name
    SCRATCH.mkdir(parents=True, exist_ok=True)
    headers = {"Authorization": f"Bearer {key.get_secret_value()}"}
    with httpx.Client(
        headers=headers, timeout=20, trust_env=False, follow_redirects=False
    ) as client:
        catalog = _get(client, "/foundation-models", {"byOutputModality": "TEXT"})
        models = []
        for item in catalog.get("modelSummaries", []):
            model_id = str(item.get("modelId", ""))
            # IDs such as `...-v1:0:200k` are context-length variants of a listed base model.
            if "TEXT" not in item.get("inputModalities", []) or model_id.count(":") > 1:
                continue
            availability = _get(
                client, f"/foundation-model-availability/{quote(model_id, safe='')}"
            )
            models.append(
                {
                    "id": model_id,
                    "name": item.get("modelName"),
                    "provider": item.get("providerName"),
                    "inference_types": item.get("inferenceTypesSupported", []),
                    "lifecycle": (item.get("modelLifecycle") or {}).get("status"),
                    "streaming": item.get("responseStreamingSupported"),
                    "authorization": availability.get("authorizationStatus"),
                    "entitlement": availability.get("entitlementAvailability"),
                    "region": availability.get("regionAvailability"),
                    "agreement": (availability.get("agreementAvailability") or {}).get("status"),
                }
            )
        profiles = _profiles(client)
    record = {
        "region": BEDROCK_REGION,
        "captured_at": datetime.now(UTC).isoformat(),
        "operations": [
            "ListFoundationModels",
            "GetFoundationModelAvailability",
            "ListInferenceProfiles",
        ],
        "inference_calls": 0,
        "models": models,
        "inference_profiles": profiles,
    }
    with destination.open("x", encoding="utf-8", newline="\n") as stream:
        json.dump(record, stream, indent=2)
        stream.write("\n")
    usable = [
        m
        for m in models
        if m["authorization"] == "AUTHORIZED"
        and m["entitlement"] == "AVAILABLE"
        and m["region"] == "AVAILABLE"
        and m["agreement"] == "AVAILABLE"
        and m["lifecycle"] == "ACTIVE"
    ]
    print(f"Catalog entries with text in and out: {len(models)}; fully available: {len(usable)}")
    print(f"System-defined inference profiles: {len(profiles)}")
    print(f"Metadata written to {destination}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0] if __doc__ else None)
    parser.add_argument("--output", type=Path, required=True)
    discover(parser.parse_args().output)


if __name__ == "__main__":
    main()
