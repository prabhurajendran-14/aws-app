"""Accepting, rejecting, typing, marking and undoing."""
import uuid

import pytest
from pydantic import ValidationError
from review_setup import NOW, Checked
from word_xml import docx_with, field, in_font, inserted, paragraph, real, run

from docqa.models import CheckChoices
from docqa.review.models import DecisionRequest, FontPiece, ParagraphBlock, RunRecord
from docqa.review.safety import edited_text
from docqa.review.service import DecisionRefused, ReviewService, ReviewUnavailable, RunNotFound
from docqa.review.typed_text import TypedTextError

TEXT = "See Section 4 and  the Provider within 30 days. The  Provider pays [INSERT DATE]."
AI = {"defined_terms": [(0, "the Provider")], "party_names": [(0, "Provider pays", 0.5)]}


@pytest.fixture
def checked(tmp_path):
    """Fixes 1 and 2 are non-breaking spaces, 3 and 4 double spaces, 5 a placeholder,
    6 a defined term and 7 an uncertain party name."""
    made = Checked(tmp_path, docx_with(paragraph(run(TEXT))), ai=AI)
    assert [(f.id, f.skill) for f in made.review().findings] == [
        (1, "placeholders"), (2, "non_breaking_spaces"), (3, "non_breaking_spaces"), (4, "spacing"),
        (5, "spacing"), (6, "defined_terms"), (7, "party_names")]
    yield made
    made.conn.close()


def text_now(checked):
    return edited_text(TEXT, checked.service.accepted_edits(checked.run_id))


def test_review_has_the_text_and_every_finding(checked):
    review = checked.review()
    assert review.blocks == [ParagraphBlock(index=0, text=TEXT, heading_level=None, fonts=[
        FontPiece(start=0, end=len(TEXT), font="Calibri", size=11)])]
    assert (review.run_id, review.document) == (checked.run_id, "made-up.docx")
    assert [TEXT[f.start:f.end] for f in review.findings] == [
        "[INSERT DATE]", " ", " ", "  ", "  ", "the Provider", "Provider pays"]
    assert [f.uncertain for f in review.findings] == [False] * 6 + [True]
    assert review.fixes_per_check == {"non_breaking_spaces": 2, "spacing": 2}


def test_each_item_offers_the_right_actions(checked):
    flag = ["correct_in_word", "not_a_problem"]
    assert {f.id: f.actions for f in checked.review().findings} == {
        1: flag, 2: ["accept", "reject"], 3: ["accept", "reject"], 4: ["accept", "reject"],
        5: ["accept", "reject"], 6: ["replace", *flag], 7: ["replace", *flag]}
    assert {f.id: f.kind for f in checked.review().findings} == {
        1: "flag", 2: "fix", 3: "fix", 4: "fix", 5: "fix", 6: "flag", 7: "flag"}
    checked.decide("accept", 2)
    checked.decide("not_a_problem", 1)
    assert [f.actions for f in checked.review().findings[:2]] == [["undo"], ["undo"]]


def test_fix_shows_the_text_before_and_after(checked):
    fix = checked.finding(2)
    assert (fix.quote, fix.after) == ("Section 4", real("Section°4"))
    assert checked.finding(6).after is None


def test_decision_shows_who_and_when(checked):
    decision = checked.decide("reject", 4).findings[3].decision
    assert (decision.action, decision.reviewer, decision.at) == ("reject", "Sam Example", NOW.isoformat())


def test_accept_all_with_one_unticked(checked):
    review = checked.decide("accept", 2, 3, 5)
    assert [f.decision and f.decision.action for f in review.findings] == [
        None, "accept", "accept", None, "accept", None, None]
    assert review.fixes_per_check == {"spacing": 1}
    assert [(e.number, e.action, e.finding_ids) for e in checked.service.history(checked.run_id)] == [
        (1, "accept", [2, 3, 5])]
    assert text_now(checked) == real(
        "See Section°4 and  the Provider within 30°days. The Provider pays [INSERT DATE].")


def test_rejected_fix_changes_nothing(checked):
    checked.decide("reject", 2)
    assert text_now(checked) == TEXT


def test_accept_all_is_all_or_nothing(checked):
    with pytest.raises(DecisionRefused) as refused:
        checked.decide("accept", 2, 1, 3)
    assert refused.value.finding_ids == [1]
    assert checked.service.history(checked.run_id) == []


def test_undo_in_any_order(checked):
    checked.decide("accept", 2)
    checked.decide("accept", 3)
    checked.decide("accept", 4)
    checked.decide("undo", 3)
    assert text_now(checked) == real(
        "See Section°4 and the Provider within 30 days. The  Provider pays [INSERT DATE].")
    checked.decide("undo", 2)
    checked.decide("accept", 3)
    assert text_now(checked) == real(
        "See Section 4 and the Provider within 30°days. The  Provider pays [INSERT DATE].")
    assert [e.action for e in checked.service.history(checked.run_id)] == [
        "accept", "accept", "accept", "undo", "undo", "accept"]


def test_undo_all_for_one_check(checked):
    checked.decide("accept", 2, 3, 4, 5)
    checked.decide("undo", 4, 5)
    assert {e.finding_id for e in checked.service.accepted_edits(checked.run_id)} == {2, 3}


def test_decided_item_must_be_undone_first(checked):
    checked.decide("accept", 2)
    with pytest.raises(DecisionRefused, match="already been decided") as refused:
        checked.decide("reject", 2)
    assert refused.value.finding_ids == [2]


def test_nothing_to_undo(checked):
    with pytest.raises(DecisionRefused, match="no decision to undo"):
        checked.decide("undo", 2)


def test_unknown_finding_is_refused(checked):
    with pytest.raises(DecisionRefused, match="not part of this document") as refused:
        checked.decide("accept", 2, 99)
    assert refused.value.finding_ids == [99]


def test_typed_replacement_and_undo(checked):
    checked.decide("replace", 6, text="the Supplier")
    assert text_now(checked) == TEXT.replace("the Provider", "the Supplier")
    assert checked.finding(6).decision.text == "the Supplier"
    checked.decide("undo", 6)
    assert text_now(checked) == TEXT
    assert [(e.action, e.text) for e in checked.service.history(checked.run_id)] == [
        ("replace", "the Supplier"), ("undo", None)]


def test_preview_shows_the_final_text_and_saves_nothing(checked):
    preview = checked.service.preview(checked.run_id, 6, "the  Supplier in clause 7")
    assert preview == real("the Supplier in clause°7")
    assert checked.service.history(checked.run_id) == []
    checked.decide("replace", 6, text="the  Supplier in clause 7")
    assert checked.finding(6).decision.text == preview
    assert preview in text_now(checked)


@pytest.mark.parametrize("text", ["", "  ", "x" * 501], ids=["empty", "spaces", "too long"])
def test_typed_text_that_is_not_allowed(checked, text):
    with pytest.raises(TypedTextError):
        checked.service.preview(checked.run_id, 6, text)
    with pytest.raises(TypedTextError):
        checked.decide("replace", 6, text=text)
    assert checked.service.history(checked.run_id) == []


@pytest.mark.parametrize("id", [1, 2], ids=["placeholder", "space fix"])
def test_only_ai_checks_can_be_typed(checked, id):
    with pytest.raises(DecisionRefused):
        checked.decide("replace", id, text="x")
    with pytest.raises(DecisionRefused):
        checked.service.preview(checked.run_id, id, "x")


def test_uncertain_finding_can_be_typed_too(checked):
    checked.decide("replace", 7, text="Supplier pays")
    assert text_now(checked) == TEXT.replace("Provider pays", "Supplier pays")


def test_change_that_only_touches_a_fix_is_fine(checked):
    checked.decide("accept", 4)  # the double space just before "the Provider"
    checked.decide("replace", 6, text="the Supplier")
    assert "4 and the Supplier within" in text_now(checked)


def shown(checked, *ids):
    """The text of the page: the original, with only the changes that the API sends."""
    text = TEXT
    changes = [change for id in ids for change in checked.finding(id).changes]
    for change in sorted(changes, key=lambda change: change.start, reverse=True):
        text = text[:change.start] + change.text + text[change.end:]
    return text


def test_accepted_finding_says_what_is_now_in_the_text(checked):
    assert all(finding.changes == [] for finding in checked.review().findings)
    checked.decide("accept", 2, 4)
    checked.decide("replace", 6, text="the Supplier in clause 7")
    assert [(c.start, c.end, c.text) for c in checked.finding(2).changes] == [(11, 12, real("°"))]
    assert shown(checked, 2, 4, 6) == text_now(checked)


@pytest.mark.parametrize("action, id", [("reject", 2), ("correct_in_word", 1), ("not_a_problem", 6)])
def test_other_decisions_change_nothing_in_the_text(checked, action, id):
    checked.decide(action, id)
    assert checked.finding(id).changes == []


def test_undo_takes_the_change_out_of_the_text(checked):
    checked.decide("accept", 2)
    checked.decide("undo", 2)
    assert checked.finding(2).changes == []


def test_accepted_font_fix_changes_no_text(tmp_path):
    made = Checked(tmp_path, docx_with(paragraph(run("The fee is due."))), font="arial_10")
    [id] = made.ids("font_and_size")
    made.decide("accept", id)
    assert made.finding(id).changes == []
    made.conn.close()


def test_overlapping_changes_are_refused(tmp_path):
    made = Checked(tmp_path, docx_with(paragraph(run("pay the  Provider now"))),
                   ai={"defined_terms": [(0, "the  Provider")]})
    [fix], [term] = made.ids("spacing"), made.ids("defined_terms")
    made.decide("accept", fix)
    with pytest.raises(DecisionRefused, match="same text") as refused:
        made.decide("replace", term, text="Buyer")  # removes the gap that the fix changes
    assert refused.value.finding_ids == [fix]

    made.decide("undo", fix)
    made.decide("replace", term, text="Buyer")
    offered = made.finding(fix)
    assert (offered.actions, offered.conflicts_with) == (["reject"], [term])
    assert made.review().fixes_per_check == {}
    with pytest.raises(DecisionRefused, match="same text"):
        made.decide("accept", fix)
    made.conn.close()


def test_broken_fix_becomes_a_flag_with_a_reason(checked):
    checked.conn.execute("UPDATE findings SET replacement = 'x' WHERE id = 2")
    broken = checked.finding(2)
    assert (broken.kind, broken.actions) == ("flag", ["correct_in_word", "not_a_problem"])
    assert broken.reason == "The suggested change is not only a change of spaces."
    with pytest.raises(DecisionRefused, match="not only a change of spaces"):
        checked.decide("accept", 2)


def test_words_that_word_fills_in_cannot_be_typed(tmp_path):
    made = Checked(tmp_path, docx_with(paragraph(run("as set out in "), field(run("clause 9")))),
                   ai={"cross_references": [(0, "clause 9")]})
    [id] = made.ids("cross_references")
    assert "Word fills in this text itself" in made.finding(id).reason
    assert made.finding(id).actions == ["correct_in_word", "not_a_problem"]
    made.conn.close()


def test_font_fix_is_offered(tmp_path):
    made = Checked(tmp_path, docx_with(paragraph(run("The fee is due."))), font="arial_10")
    [id] = made.ids("font_and_size")
    fix = made.finding(id)
    assert (fix.kind, fix.actions, fix.reason) == ("fix", ["accept", "reject"], None)
    assert fix.after == fix.quote == "The fee is due."  # no word changes
    assert fix.suggested_fix == "Set the wrong text in this paragraph to Arial 10 pt."
    assert made.decide("reject", id).fixes_per_check == {}
    made.conn.close()


@pytest.mark.parametrize("part, reason", [
    (inserted(run("due")), "This paragraph has tracked changes."),
    (field(in_font("Georgia", 9, "clause 4")),
     "Some of the wrong text is filled in by Word itself, such as an automatic cross-reference. "
     "Word could undo the change, so correct this paragraph in Word."),
], ids=["tracked change", "cross-reference"])
def test_font_that_cannot_be_fixed_stays_a_flag(tmp_path, part, reason):
    made = Checked(tmp_path, docx_with(paragraph(in_font("Georgia", 9, "The fee "), part)))
    [id] = made.ids("font_and_size")
    flag = made.finding(id)
    assert (flag.kind, flag.after, flag.reason) == ("flag", None, reason)
    assert flag.actions == ["correct_in_word", "not_a_problem"]
    assert flag.suggested_fix == "Clear the direct formatting on this text."  # today's advice for Word
    assert made.review().fixes_per_check == {}
    with pytest.raises(DecisionRefused) as refused:
        made.decide("accept", id)
    assert str(refused.value) == reason
    made.decide("correct_in_word", id)
    assert made.finding(id).decision.action == "correct_in_word"
    made.conn.close()


@pytest.mark.parametrize("change", [
    {"finding_ids": []}, {"finding_ids": [1, 1]}, {"reviewer": ""}, {"reviewer": "   "},
    {"reviewer": "x" * 101}, {"action": "replace"}, {"action": "replace", "text": "x", "finding_ids": [1, 2]},
    {"action": "accept", "text": "x"}, {"action": "delete"},
], ids=str)
def test_badly_formed_request(change):
    with pytest.raises(ValidationError):
        DecisionRequest(**{"action": "accept", "finding_ids": [1], "reviewer": "Sam"} | change)


def test_run_that_cannot_be_reviewed(checked):
    unknown = str(uuid.uuid4())
    with pytest.raises(RunNotFound):
        checked.service.review(unknown)
    with pytest.raises(RunNotFound):
        checked.service.history(unknown)

    class OneRun:
        def __init__(self, **change):
            self.run = checked.runs.record(checked.run_id).model_copy(update=change)

        def record(self, run_id) -> RunRecord:
            return self.run

    class NoFile:
        def read(self, run_id):
            return None

    for runs, originals in [(OneRun(choices=None), checked.originals), (OneRun(), NoFile()),
                            (OneRun(status="rejected_input"), checked.originals)]:
        with pytest.raises(ReviewUnavailable, match="Upload it again"):
            ReviewService(runs, originals, now=lambda: NOW).review(checked.run_id)
    assert isinstance(OneRun().run.choices, CheckChoices)
