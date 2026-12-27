"""The sentences about AI checks that did not run."""
import pytest

from docqa.display import not_checked

NO_KEY = "LLM not configured; rules-only report"  # also in runs that were saved earlier
NO_ANSWER = "LLM unavailable: defined_terms: API still failing after 3 retries"


def ai_lines(failed):
    return not_checked("final", 0, 0, True, failed)[3:]


def test_nothing_is_said_when_every_check_ran():
    assert ai_lines({}) == []


@pytest.mark.parametrize("reason, words", [
    (NO_KEY, "the AI service is not connected."),
    (NO_ANSWER, "the AI service did not answer."),
    ("skipped: LLM unavailable", "the AI service did not answer."),
    ("unexpected error: AuthenticationError", "the AI service did not accept the API key."),
    ("unexpected error: PermissionDeniedError", "the AI service did not accept the API key."),
    ("reached the cap of 30 calls for this document", "this document needs more AI requests than the limit allows."),
    ("party_names: the AI's answer was not in the right form, 2 times", "the AI's answer could not be used."),
    ("party_names: the model replied without calling a tool", "the AI's answer could not be used."),
    ("party_names: no report after 8 turns", "the AI's answer could not be used."),
    ("unexpected error: BadRequestError", "of an unexpected error."),
    ("too long: 421 paragraphs, limit 420", "the document is too long for the AI checks."),
    ("out of time: the AI checks may take 300 seconds", "the AI checks took too long."),
    ("something new", "of an unexpected error."),
])
def test_each_reason_is_in_plain_words(reason, words):
    assert ai_lines({"party_names": reason}) == [f"Party names were not checked, because {words}"]


def test_checks_with_the_same_reason_share_a_line_and_others_have_their_own():
    assert ai_lines({"defined_terms": NO_ANSWER, "cross_references": "cross_references: no report after 8 turns",
                     "party_names": "skipped: LLM unavailable"}) == [
        "Defined terms and party names were not checked, because the AI service did not answer.",
        "Cross-references were not checked, because the AI's answer could not be used."]
