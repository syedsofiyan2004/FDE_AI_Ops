from uuid import uuid4

import pytest
from pydantic import ValidationError

from app.modules.iam.permissions import BUNDLE_PERMISSIONS, Bundle, effective_permissions
from app.modules.iam.security import csrf_matches, csrf_token, new_session_token, session_digest
from app.modules.prompts.admin_schemas import PublishVersion
from app.modules.prompts.admin_service import (
    PromptConflictError,
    PromptSelfPublishError,
    activation_action,
    ensure_independent_publisher,
)
from app.modules.prompts.models import PromptVersionStatus
from tests.support import make_settings


def test_role_bundles_match_approved_sets_exactly() -> None:
    # Knowledge permissions added by ADR-035 at the owner's request; nothing else changed.
    assert {
        Bundle.SUPPORT_ANALYST: {"traces:read", "prompts:read", "config:read", "knowledge:read"},
        Bundle.PROMPT_MANAGER: {
            "prompts:read",
            "prompts:write",
            "prompts:publish",
            "playground:run",
            "traces:read",
            "config:read",
            "knowledge:read",
            "knowledge:write",
            "knowledge:approve",
            "knowledge:publish",
        },
        Bundle.AUDITOR: {"audit:read", "prompts:read", "config:read", "knowledge:read"},
        Bundle.ADMINISTRATOR: {
            "prompts:read",
            "prompts:write",
            "prompts:publish",
            "playground:run",
            "config:read",
            "config:write",
            "traces:read",
            "audit:read",
            "users:manage",
            "knowledge:read",
            "knowledge:write",
            "knowledge:approve",
            "knowledge:publish",
        },
    } == BUNDLE_PERMISSIONS
    assert effective_permissions((Bundle.AUDITOR, Bundle.SUPPORT_ANALYST)) == {
        "audit:read",
        "prompts:read",
        "config:read",
        "traces:read",
        "knowledge:read",
    }
    assert effective_permissions(()) == frozenset()


def test_csrf_requires_both_values_bound_to_current_session() -> None:
    token = new_session_token()
    value = csrf_token(token)
    assert len(token) == 43
    assert session_digest(token) != value
    assert csrf_matches(token, value, value)
    assert not csrf_matches(token, None, value)
    assert not csrf_matches(token, value, None)
    assert not csrf_matches(token, "é", "é")
    assert not csrf_matches(new_session_token(), value, value)


def test_prompt_transition_distinguishes_publish_rollback_and_conflict() -> None:
    assert activation_action(PromptVersionStatus.DRAFT) == "prompt.published"
    assert activation_action(PromptVersionStatus.ARCHIVED) == "prompt.rolled_back"
    with pytest.raises(PromptConflictError):
        activation_action(PromptVersionStatus.ACTIVE)


def test_a_draft_needs_a_publisher_other_than_its_author() -> None:
    author, reviewer = uuid4(), uuid4()
    with pytest.raises(PromptSelfPublishError) as raised:
        ensure_independent_publisher(PromptVersionStatus.DRAFT, str(author), author)
    assert raised.value.status_code == 403
    assert raised.value.code == "prompt_self_publish_forbidden"
    ensure_independent_publisher(PromptVersionStatus.DRAFT, str(author), reviewer)
    ensure_independent_publisher(PromptVersionStatus.DRAFT, "system:seed", reviewer)
    ensure_independent_publisher(PromptVersionStatus.ARCHIVED, str(author), author)


def test_publish_note_is_required_and_trimmed() -> None:
    body = PublishVersion(change_note="  Synthetic revision.  ", expected_active_id=None)
    assert body.change_note == "Synthetic revision."
    with pytest.raises(ValidationError):
        PublishVersion(change_note=" ", expected_active_id=None)
    with pytest.raises(ValidationError):
        PublishVersion.model_validate({"change_note": "The active identity must be explicit."})


def test_api_can_connect_with_runtime_secret_but_not_without_it() -> None:
    settings = make_settings(postgres_password=None)
    assert settings.application_database_url.username == "aiops_runtime"
    with pytest.raises(ValueError, match="required for migration"):
        _ = settings.database_url
    with pytest.raises(ValueError, match="POSTGRES_APP_PASSWORD"):
        _ = make_settings(postgres_app_password=None).application_database_url
