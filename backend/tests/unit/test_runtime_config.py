import pytest
from pydantic import ValidationError

from app.modules.runtime_config.schemas import RuntimeValues, UpdateRuntimeConfig
from tests.support import MODEL

VALID = {
    "model": MODEL,
    "temperature": 0.6,
    "max_output_tokens": 64,
    "timeout_seconds": 90,
    "keep_alive": "5m",
}


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("model", "http://example.test?data=value"),
        ("temperature", -0.1),
        ("temperature", 2.1),
        ("temperature", float("nan")),
        ("temperature", "0.5"),
        ("max_output_tokens", 0),
        ("max_output_tokens", 4097),
        ("max_output_tokens", 5.5),
        ("max_output_tokens", True),
        ("timeout_seconds", 0.5),
        ("timeout_seconds", 601),
        ("keep_alive", "2d"),
        ("keep_alive", "1m30s"),
        ("keep_alive", "999999999h"),
        ("capture_messages", True),
        ("ollama_base_url", "http://example.test"),
    ],
)
def test_runtime_fields_reject_invalid_or_protected_values(field: str, value: object) -> None:
    with pytest.raises(ValidationError) as caught:
        RuntimeValues.model_validate({**VALID, field: value})
    assert caught.value.errors()[0]["loc"] == (field,)


def test_runtime_update_requires_note_and_expected_version() -> None:
    parsed = UpdateRuntimeConfig.model_validate(
        {
            "settings": {**VALID, "keep_alive": "-1"},
            "change_note": "  Change output limit.  ",
            "expected_version": 1,
        }
    )
    assert parsed.change_note == "Change output limit."
    assert parsed.settings.keep_alive == "-1"
    with pytest.raises(ValidationError):
        UpdateRuntimeConfig.model_validate(
            {
                "settings": VALID,
                "change_note": "   ",
                "expected_version": "1",
            }
        )
