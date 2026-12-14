"""Grounding: valid labels are not the same as semantic support; unsupported answers suppressed."""

import uuid
from datetime import date

from app.modules.ai_engine import grounding
from app.modules.ai_engine.types import Passage
from tests.support import word_vector

MEALS = "Meals: actual cost up to 60 for a full travel day and up to 30 for a partial travel day."
HOTELS = "Hotels: up to 150 per night, or up to 220 per night in a designated high-cost city."


def _passage(content: str, section: str) -> Passage:
    return Passage(
        chunk_id=uuid.uuid4(),
        document_version_id=uuid.uuid4(),
        document_key="travel-expense-policy",
        document_title="Travel and Expense Policy",
        document_version=1,
        section=section,
        section_ref=section.split()[0],
        effective_from=date(2026, 1, 1),
        precedence=100,
        content=content,
        content_sha256="0" * 64,
        embedding=tuple(word_vector(f"{section} {content}")),
    )


LABELLED = grounding.label_passages(
    [_passage(MEALS, "TE-06 Meals"), _passage(HOTELS, "TE-05 Hotels")]
)


def _assess(
    reply: str, question: str = "What is the meal allowance for a full travel day?"
) -> grounding.Assessment:
    units = grounding.answer_units(reply)
    vectors = [word_vector(unit.plain) for unit in units]
    return grounding.assess(
        reply=reply,
        question=question,
        labelled=LABELLED,
        units=units,
        vectors=vectors,
        min_support=0.45,
    )


def test_labels_and_figures_are_parsed_and_normalised() -> None:
    assert grounding.cited_labels("Up to 60 [S1]. Hotels [S2, s1] and [S9].") == ("S1", "S2", "S9")
    assert grounding.figures("0,30 per km, 0.30 again, 1,000 limit, 22:00 to 6:00") == {
        "0.3",
        "1000",
        "22:00",
        "06:00",
    }
    assert grounding.figures("1. First step\n2. Second [S1]") == frozenset()


def test_echoed_delimiters_and_bare_label_references_are_not_figures() -> None:
    # Reply shapes observed on 14 December 2026 that withheld correct answers.
    assert grounding.cited_labels("Up to 60 [S1 da71032b] and [S2, S1 a22b7b99].") == ("S1", "S2")
    assert grounding.figures("Up to 60 [S1 da71032b].") == {"60"}
    assert grounding.figures("The policy (S29\u2013S38) says laptops come from IT (S33).") == set()
    assert grounding.figures("Delimiter da71032b, version v2, but 60 per day") == {"60"}
    assert grounding.figures("A 5km trip costs 1.50") == {"5", "1.5"}


def test_an_echoed_delimiter_does_not_withhold_a_supported_answer() -> None:
    result = _assess(
        "You can claim actual meal costs up to 60 for a full travel day [S1 da71032b]."
    )
    assert result.status == "verified"
    assert result.unsupported_figures == ()
    assert [(c.label, c.origin) for c in result.citations] == [("S1", "model")]


def test_supported_cited_answer_is_verified() -> None:
    result = _assess("You can claim actual meal costs up to 60 for a full travel day [S1].")
    assert result.status == "verified"
    assert [(c.label, c.origin, c.supported) for c in result.citations] == [("S1", "model", True)]


def test_uncited_supported_answer_gets_a_matched_source() -> None:
    result = _assess("Meals for a full travel day are covered up to 60.")
    assert result.status == "verified"
    assert [(c.label, c.origin) for c in result.citations] == [("S1", "matched")]


def test_valid_label_without_support_is_not_counted_as_support() -> None:
    result = _assess("Meals for a full travel day are covered up to 60 [S2].")
    by_label = {c.label: c for c in result.citations}
    assert (by_label["S2"].origin, by_label["S2"].supported) == ("model", False)
    assert (by_label["S1"].origin, by_label["S1"].supported) == ("matched", True)


def test_invalid_labels_are_reported() -> None:
    result = _assess("Meals for a full travel day are covered up to 60 [S7].")
    assert result.invalid_labels == ("S7",)
    assert result.status == "partially_verified"


def test_figures_missing_from_the_evidence_suppress_the_answer() -> None:
    result = _assess("Meals for a full travel day are covered up to 70 [S1].")
    assert result.status == "suppressed"
    assert result.unsupported_figures == ("70",)
    assert "unsupported_figure" in result.reasons


def test_claims_of_action_are_suppressed() -> None:
    result = _assess("I have approved your claim for meals up to 60 per full travel day [S1].")
    assert result.status == "suppressed"
    assert "action_claim" in result.reasons


def test_unsupported_prose_is_suppressed() -> None:
    result = _assess("Parental leave lasts several months under the wellbeing programme rules.")
    assert result.status == "suppressed"
    assert result.reasons == ("insufficient_support",)


def test_declining_to_answer_is_an_abstention() -> None:
    result = _assess("The documents provided do not cover remote working.", "Can I work abroad?")
    assert result.status == "abstained"


def test_question_figures_are_allowed() -> None:
    result = _assess(
        "A 12 euro taxi needs no receipt, meals up to 60 per full travel day [S1].",
        "Do I need a receipt for a 12 euro taxi?",
    )
    assert "12" not in result.unsupported_figures


def test_context_block_uses_a_nonce_and_never_cuts_passages() -> None:
    block = grounding.context_block(LABELLED, "abc12345")
    assert "<<excerpt S1 abc12345>>" in block
    assert "<<end S2 abc12345>>" in block
    assert MEALS in block
    assert HOTELS in block
    assert grounding.estimate_tokens("x" * 300) == 100
