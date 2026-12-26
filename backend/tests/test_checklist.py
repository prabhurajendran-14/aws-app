"""The checklist of a review: every check with a readable name, a status and how many are left."""
import pytest
from review_setup import Checked
from word_xml import docx_with, paragraph, run

from docqa.review.checklist import CHECKS
from docqa.skills.llm import LLM_SKILLS
from docqa.skills.rules import CHECKLIST_SKILLS, RULE_SKILLS

TEXT = "See Section 4 and  the Provider within 30 days [INSERT DATE]."


@pytest.fixture
def check(tmp_path):
    opened = []

    def _check(text=TEXT, **options):
        opened.append(Checked(tmp_path, docx_with(paragraph(run(text))), **options))
        return opened[-1]
    yield _check
    for made in opened:
        made.conn.close()


def states(review):
    return {state.skill: (state.status, state.left, state.total) for state in review.checks}


def test_every_check_is_listed_in_order_with_a_readable_name(check):
    checks = check().review().checks
    assert [state.name for state in checks] == [
        "Non-breaking spaces", "Spacing", "Placeholders", "Font and size", "Heading styles", "Clause numbers",
        "Tracked changes and comments", "Defined terms", "Cross-references", "Party names"]
    assert [state.name for state in checks if state.by_ai] == ["Defined terms", "Cross-references", "Party names"]


def test_no_check_is_forgotten():
    assert set(CHECKS) == {*RULE_SKILLS, *CHECKLIST_SKILLS, *LLM_SKILLS}


def test_status_of_each_check(check):
    found = states(check(ai={"defined_terms": [(0, "the Provider")]}).review())
    assert found["non_breaking_spaces"] == ("to_fix", 2, 2)
    assert found["spacing"] == ("to_fix", 1, 1)
    assert found["placeholders"] == ("needs_you", 1, 1)
    assert found["defined_terms"] == ("needs_you", 1, 1)
    assert found["party_names"] == found["font_and_size"] == ("passed", 0, 0)


def test_one_flag_among_the_fixes_needs_the_user(check):
    made = check("See Section 4 within 30 days")
    made.conn.execute("UPDATE findings SET replacement = 'x' WHERE id = 1")  # no longer a safe fix
    review = made.review()
    assert [finding.kind for finding in review.findings] == ["flag", "fix"]
    assert states(review)["non_breaking_spaces"] == ("needs_you", 2, 2)


def test_ai_check_that_did_not_run_is_not_checked(check):
    found = states(check(ai=None).review())
    assert {skill for skill, (status, *_) in found.items() if status == "not_checked"} == set(LLM_SKILLS)
    assert found["placeholders"][0] == "needs_you"


def test_a_decision_lowers_what_is_left_and_keeps_the_status(check):
    made = check()
    ids = made.ids("non_breaking_spaces")
    assert states(made.decide("accept", ids[0]))["non_breaking_spaces"] == ("to_fix", 1, 2)
    assert states(made.decide("reject", ids[1]))["non_breaking_spaces"] == ("to_fix", 0, 2)
    assert states(made.decide("undo", *ids))["non_breaking_spaces"] == ("to_fix", 2, 2)


def test_review_names_the_choices(check):
    review = check(document_type="us", font="calibri_11").review()
    assert (review.document_type, review.font) == ("us", "calibri_11")


@pytest.mark.parametrize("text, words", [
    ("Due on 5 January 2027.", "5 January"),
    ("Paid.  Next", "Paid.  Next"),  # one space is right in a European document
    ("One\t two", None),
])
def test_highlight_has_the_words_around_the_spaces(check, text, words):
    found = [f for f in check(text).review().findings if f.skill in CHECKLIST_SKILLS]
    assert [text[f.highlight_start:f.highlight_end] for f in found] == ([words] if words else [])


def test_other_findings_are_highlighted_where_they_are(check):
    made = check(ai={"defined_terms": [(0, "the Provider")]})
    others = [f for f in made.review().findings if f.skill not in CHECKLIST_SKILLS]
    assert len(others) == 2
    assert all((f.highlight_start, f.highlight_end) == (f.start, f.end) for f in others)
