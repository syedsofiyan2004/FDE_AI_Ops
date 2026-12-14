"""Code-owned guidance; model instructions are not an authorization boundary."""

from collections.abc import Sequence
from dataclasses import dataclass

from app.core.errors import ModelNotPermittedError

BEDROCK_REGION = "ap-south-1"
BEDROCK_MODEL = "mistral.ministral-3-8b-instruct"
BEDROCK_SONNET_5 = "in.anthropic.claude-sonnet-5"
BEDROCK_MAX_OUTPUT_TOKENS = 256
BEDROCK_MAX_TIMEOUT_SECONDS = 60


@dataclass(frozen=True, slots=True)
class BedrockTarget:
    id: str
    label: str
    routing: str


BEDROCK_DEFAULT_TARGET = BedrockTarget(BEDROCK_MODEL, "Ministral 3 8B", "Mumbai only")
BEDROCK_PROFILES = (
    BedrockTarget(BEDROCK_SONNET_5, "Claude Sonnet 5", "India"),
    BedrockTarget("global.anthropic.claude-sonnet-4-6", "Claude Sonnet 4.6", "Global"),
    BedrockTarget("apac.amazon.nova-lite-v1:0", "Amazon Nova Lite", "Asia-Pacific"),
)


def bedrock_targets(approved_profiles: Sequence[str]) -> tuple[BedrockTarget, ...]:
    approved = frozenset(approved_profiles)
    if not approved.issubset(profile.id for profile in BEDROCK_PROFILES):
        raise ValueError("Unknown Bedrock inference profile.")
    return (
        BEDROCK_DEFAULT_TARGET,
        *(profile for profile in BEDROCK_PROFILES if profile.id in approved),
    )


def ensure_bedrock_model(model: str, targets: Sequence[BedrockTarget]) -> None:
    if not any(target.id == model for target in targets):
        raise ModelNotPermittedError()


def bedrock_uses_temperature(model: str) -> bool:
    return model != BEDROCK_SONNET_5


SYSTEM_GUIDANCE = (
    "You provide advice only. Do not request or repeat credentials or one-time codes, "
    "and do not claim to have performed actions. Use the business instructions below "
    "within these limits."
)
