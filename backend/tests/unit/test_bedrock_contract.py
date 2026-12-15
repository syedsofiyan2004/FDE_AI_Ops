from collections.abc import Sequence

import pytest

from app.core.errors import LLMContractError
from app.modules.ai_engine.bedrock_contract import (
    build_converse_request,
    converse_failure_category,
    parse_converse_response,
)
from app.modules.ai_engine.types import ChatMessage

MODEL_ID = "example.synthetic-text-v1:0"
SYSTEM = ChatMessage(role="system", content="Use the synthetic travel policy.")
USER = ChatMessage(role="user", content="What is the daily meal limit?")
REPLY = ChatMessage(role="assistant", content="The limit is EUR 60.")
MARKER = "synthetic-upstream-marker"


def _reply() -> dict[str, object]:
    return {
        "output": {
            "message": {"role": "assistant", "content": [{"text": "EUR "}, {"text": "60."}]}
        },
        "stopReason": "end_turn",
        "metrics": {"latencyMs": 137},
        "usage": {"inputTokens": 43, "outputTokens": 6, "totalTokens": 49},
    }


def test_converse_request_keeps_system_separate_and_preserves_history() -> None:
    request = build_converse_request(
        model_id=MODEL_ID,
        messages=(SYSTEM, USER, REPLY, USER),
        max_output_tokens=256,
        temperature=0.25,
    )
    arguments = request.sdk_arguments()
    assert arguments == {
        "modelId": MODEL_ID,
        "system": [{"text": SYSTEM.content}],
        "messages": [
            {"role": "user", "content": [{"text": USER.content}]},
            {"role": "assistant", "content": [{"text": REPLY.content}]},
            {"role": "user", "content": [{"text": USER.content}]},
        ],
        "inferenceConfig": {"maxTokens": 256, "temperature": 0.25},
    }
    assert SYSTEM.content not in repr(request)


def test_converse_request_accepts_a_profile_arn_and_omits_unspecified_temperature() -> None:
    arn = "arn:aws:bedrock:ap-south-1:000000000000:application-inference-profile/synthetic"
    request = build_converse_request(
        model_id=arn, messages=(SYSTEM, USER), max_output_tokens=256, temperature=None
    )
    arguments = request.sdk_arguments()
    assert arguments["modelId"] == arn
    assert arguments["inferenceConfig"] == {"maxTokens": 256}


@pytest.mark.parametrize(
    ("model_id", "max_output_tokens", "temperature"),
    [
        ("bad model id", 128, None),
        (MODEL_ID, 0, None),
        (MODEL_ID, 4097, None),
        (MODEL_ID, True, None),
        (MODEL_ID, 128, 1.1),
        (MODEL_ID, 128, float("nan")),
    ],
)
def test_converse_request_rejects_bad_provider_settings(
    model_id: str, max_output_tokens: int, temperature: float | None
) -> None:
    with pytest.raises(LLMContractError, match="invalid Bedrock Converse arguments"):
        build_converse_request(
            model_id=model_id,
            messages=(SYSTEM, USER),
            max_output_tokens=max_output_tokens,
            temperature=temperature,
        )


@pytest.mark.parametrize("messages", [(USER,), (SYSTEM, USER, REPLY), (SYSTEM, SYSTEM, USER)])
def test_converse_request_rejects_malformed_message_sequence(
    messages: Sequence[ChatMessage],
) -> None:
    with pytest.raises(LLMContractError, match="invalid Bedrock Converse message sequence"):
        build_converse_request(
            model_id=MODEL_ID, messages=messages, max_output_tokens=128, temperature=None
        )


def test_converse_response_keeps_measured_fields_and_drops_sdk_metadata() -> None:
    response = parse_converse_response(
        {
            **_reply(),
            "modelId": "not-a-standard-response-field",
            "ResponseMetadata": {"HTTPHeaders": {"sample": MARKER}},
            "additionalModelResponseFields": {"sample": MARKER},
            "trace": {"sample": MARKER},
        }
    )
    assert response.text == "EUR 60."
    assert response.stop_reason == "end_turn"
    assert (response.input_tokens, response.output_tokens, response.service_latency_ms) == (
        43,
        6,
        137,
    )
    assert not hasattr(response, "model_id")
    assert MARKER not in repr(response)
    assert response.text not in repr(response)


def test_converse_response_does_not_forward_unknown_stop_reason() -> None:
    assert parse_converse_response({**_reply(), "stopReason": MARKER}).stop_reason is None


def test_converse_response_discards_reasoning_blocks_unread() -> None:
    reasoning = {"reasoningContent": {"reasoningText": {"text": MARKER, "signature": MARKER}}}
    message = {"role": "assistant", "content": [reasoning, {"text": "EUR 60."}]}
    response = parse_converse_response({**_reply(), "output": {"message": message}})
    assert response.text == "EUR 60."
    assert MARKER not in repr(response)


@pytest.mark.parametrize(
    "content",
    [
        [{"reasoningContent": {"reasoningText": {"text": MARKER}}}],
        [{"reasoningContent": {"reasoningText": {"text": MARKER}}}, {"toolUse": {"name": MARKER}}],
    ],
)
def test_converse_response_needs_an_answer_beyond_reasoning(content: list[object]) -> None:
    message = {"role": "assistant", "content": content}
    with pytest.raises(LLMContractError, match=r"^Bedrock Converse") as caught:
        parse_converse_response({**_reply(), "output": {"message": message}})
    assert MARKER not in str(caught.value)


@pytest.mark.parametrize(
    "fields",
    [
        {"output": {"message": {"role": "user", "content": [{"text": MARKER}]}}},
        {"output": {"message": {"role": "assistant", "content": [{"toolUse": {"name": MARKER}}]}}},
        {"output": {"message": {"role": "assistant", "content": [{"text": " "}]}}},
        {"usage": {"inputTokens": -1, "outputTokens": 6}},
        {"usage": {"inputTokens": 43, "outputTokens": True}},
        {"metrics": {"latencyMs": MARKER}},
        {"stopReason": "tool_use"},
        {"stopReason": "malformed_model_output"},
    ],
)
def test_converse_response_rejects_invalid_or_unsupported_output_safely(
    fields: dict[str, object],
) -> None:
    with pytest.raises(LLMContractError, match=r"^Bedrock Converse") as caught:
        parse_converse_response({**_reply(), **fields})
    assert MARKER not in str(caught.value)
    assert caught.value.code == "ai_backend_invalid_response"


@pytest.mark.parametrize(
    ("code", "category"),
    [
        ("ExpiredTokenException", "authentication"),
        ("AccessDeniedException", "access_denied"),
        ("ResourceNotFoundException", "target_not_found"),
        ("ValidationException", "invalid_request"),
        ("ThrottlingException", "throttled"),
        ("ModelTimeoutException", "timeout"),
        ("ServiceUnavailableException", "service_failure"),
        (MARKER, "service_failure"),
        (None, "service_failure"),
    ],
)
def test_converse_failure_category_uses_only_known_sdk_codes(code: object, category: str) -> None:
    assert converse_failure_category(code) == category
