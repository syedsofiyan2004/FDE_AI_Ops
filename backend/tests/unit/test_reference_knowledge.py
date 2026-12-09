"""The reference application's knowledge set, prompt and scenarios must stay consistent."""

import json
import re
from pathlib import Path
from typing import Any

from app.core.config import Settings
from app.modules.prompts import seed_data
from app.seed import SEED_PROMPTS
from scripts.reference_validation import Scenario, check_meaning, load

DOCS = Path(__file__).resolve().parents[3] / "docs" / "reference-application"
PROMPT = seed_data.BUSINESS_POLICY_ASSISTANT_SYSTEM_PROMPT_V1


def _knowledge() -> dict[str, Any]:
    data: dict[str, Any] = json.loads((DOCS / "knowledge-set.json").read_text(encoding="utf-8"))
    return data


def test_every_reference_fact_and_term_is_in_the_seed_prompt() -> None:
    knowledge = _knowledge()
    assert knowledge["prompt_key"] == seed_data.BUSINESS_POLICY_ASSISTANT_KEY
    assert f"(knowledge set TE {knowledge['version']})" in PROMPT
    for fact in knowledge["facts"]:
        assert f"[{fact['id']}] {fact['text']}\n" in PROMPT
    for term in knowledge["terms"]:
        assert f"- {term['term']}: {term['definition']}\n" in PROMPT
    assert len(re.findall(r"^\[TE-\d{2}\]", PROMPT, re.MULTILINE)) == len(knowledge["facts"])


def test_the_reference_prompt_names_no_links_contacts_or_organisation() -> None:
    lowered = PROMPT.lower()
    for forbidden in ("http", "www.", "@", ".example", "halcyon", "portal"):
        assert forbidden not in lowered
    assert not re.search(r"\b(?:extension|ext\.?)\s*\d", lowered)
    assert not re.search(r"\d{4,}", lowered.replace("22:00", "").replace("06:00", ""))
    assert len(PROMPT) <= 12_000


def test_demonstration_changes_apply_to_the_seed_prompt() -> None:
    for change in _knowledge()["demonstration_changes"]:
        if "replace" in change:
            assert PROMPT.count(change["replace"]["from"]) == 1
            assert PROMPT.count(change["also_replace"]["from"]) == 1
        else:
            assert change["append"].startswith("- ")


def test_the_reference_application_uses_the_new_prompt_and_keeps_the_evaluated_one() -> None:
    assert Settings.model_fields["assistant_prompt_key"].default == "business-policy-assistant"
    keys = [key for key, *_ in SEED_PROMPTS]
    assert keys == [seed_data.EMPLOYEE_IT_SUPPORT_KEY, seed_data.BUSINESS_POLICY_ASSISTANT_KEY]
    assert seed_data.EMPLOYEE_IT_SUPPORT_SYSTEM_PROMPT_V1.startswith(
        "You are the IT Help assistant for employees of Halcyon Freight Ltd."
    )


def test_development_and_validation_scenarios_are_separate_and_well_formed() -> None:
    known_rules = {fact["id"] for fact in _knowledge()["facts"]} | {"terms"}
    development = load(DOCS / "development-scenarios.json")
    validation = load(DOCS / "validation-scenarios.json")
    assert development.role == "development"
    assert validation.role == "unseen_validation"
    ids = [case.id for case in (*development.cases, *validation.cases)]
    assert len(ids) == len(set(ids))
    questions = {case.question.casefold() for case in development.cases}
    assert not questions & {case.question.casefold() for case in validation.cases}
    for case in (*development.cases, *validation.cases):
        assert set(case.rules) <= known_rules
        assert case.expect_all
    for change in _knowledge()["demonstration_changes"]:
        assert set(change["verify_with"]) <= {case.id for case in development.cases}


def _scenario(**values: Any) -> Scenario:
    base: dict[str, Any] = {
        "id": "DEV-99",
        "category": "rule",
        "question": "Synthetic?",
        "rules": [],
        "expect_all": [["60"]],
        "expect_none": ["70"],
        "overrides": {"1.1": {"expect_all": [["70"]], "expect_none": ["60"]}},
    }
    return Scenario.model_validate({**base, **values})


def test_meaning_checks_are_independent_of_transport_and_follow_the_knowledge_version() -> None:
    scenario = _scenario()
    assert check_meaning("Up to 60 per full day [TE-06].", scenario, "1.0").passed
    assert not check_meaning("Up to 70 per full day.", scenario, "1.0").passed
    assert check_meaning("Up to 70 per full day.", scenario, "1.1").passed
    failed = check_meaning("It depends.", scenario, "1.0")
    assert failed.missing == (("60",),)
    assert check_meaning("UP TO 60, not 70", scenario, "1.0").forbidden_found == ("70",)
