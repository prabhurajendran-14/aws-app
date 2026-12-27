"""What the Download page shows: the corrected text, the marked places and the safety checks."""
import io

import pytest
from docx import Document
from review_setup import Checked
from word_xml import docx_with, in_font, paragraph, real, run, save

from docqa.api_positions import result_for_javascript
from docqa.review import service
from docqa.review.models import HistoryEntry, TextEdit
from docqa.review.safety import changed_words, place_after
from docqa.review.word_text import CannotEdit, corrected_docx

PROVIDER = {"defined_terms": [(0, "the Provider")]}


@pytest.fixture
def check(tmp_path):
    opened = []

    def _check(*paragraphs, **options):
        opened.append(Checked(tmp_path, docx_with(*paragraphs), **options))
        return opened[-1]
    yield _check
    for made in opened:
        made.conn.close()


def result_of(checked):
    return checked.service.corrected(checked.run_id)[0]


def marked(result):
    """The marked words, as they are in the shown text."""
    texts = {block.index: block.text for block in result.blocks}
    return [(mark.finding_id, texts[mark.paragraph_index][mark.start:mark.end]) for mark in result.marks]


def safety(result):
    return {check.check: check.status for check in result.safety_checks}


# --- The text and its fonts ---------------------------------------------------------------

def test_blocks_are_the_corrected_text_in_its_new_font(check):
    checked = check(paragraph(in_font("Georgia", 9, "See Section 4")))
    checked.decide("accept", *checked.ids(action="accept"))
    result = result_of(checked)
    [block] = result.blocks
    assert (result.result, block.text, result.marks) == ("ready", real("See Section°4"), [])
    assert [(piece.start, piece.end, piece.font, piece.size) for piece in block.fonts] == [(0, 13, "Calibri", 11)]


def test_blocks_are_read_from_the_copy_itself(check, monkeypatch):
    """What the page shows must be what is in the file, also when a safety check finds it wrong."""
    checked = check(paragraph(run("First")))
    monkeypatch.setattr(service, "corrected_docx", lambda *_: docx_with(paragraph(run("Other"))))
    assert result_of(checked).blocks[0].text == "Other"


# --- The marked places --------------------------------------------------------------------

def test_open_finding_moves_with_a_longer_replacement_before_it(check):
    checked = check(paragraph(run("Pay the Provider within 30 days")), ai=PROVIDER)
    [fix], [term] = checked.ids("non_breaking_spaces"), checked.ids("defined_terms")
    checked.decide("replace", term, text="the Supplier of the Services")
    result = result_of(checked)
    assert result.blocks[0].text == real("Pay the Supplier of the Services within 30 days")
    assert (result.result, marked(result)) == ("draft", [(fix, "30 days")])


def test_two_accepted_changes_before_an_open_finding(check):
    checked = check(paragraph(run("Pay  the Provider  within 30 days")), ai=PROVIDER)
    [fix] = checked.ids("non_breaking_spaces")
    checked.decide("accept", *checked.ids("spacing"))
    result = result_of(checked)
    assert result.blocks[0].text == "Pay the Provider within 30 days"
    assert (fix, "30 days") in marked(result) and (checked.ids("defined_terms")[0], "the Provider") in marked(result)


def test_only_open_findings_and_those_for_word_are_marked(check):
    checked = check(paragraph(run("Section 4, Section 5 and Section 6 [INSERT DATE] [INSERT NAME]")))
    first, second, third = checked.ids("non_breaking_spaces")
    date, name = checked.ids(action="correct_in_word")
    checked.decide("accept", first)
    checked.decide("reject", second)
    checked.decide("correct_in_word", date)
    checked.decide("not_a_problem", name)
    result = result_of(checked)
    assert dict(marked(result)) == {third: "Section 6", date: "[INSERT DATE]"}


def test_positions_count_like_javascript(check):
    checked = check(paragraph(run("🙂 See Section 4")), paragraph(run("🙂 Section 5")))
    checked.decide("accept", checked.ids()[1])
    result = result_of(checked)
    assert [(mark.start, mark.end) for mark in result.marks] == [(6, 15)]
    shown = result_for_javascript(result)
    assert [(mark.start, mark.end) for mark in shown.marks] == [(7, 16)]
    assert shown.blocks[0].fonts[0].end == 16


def edit(start, end, replacement):
    return TextEdit(finding_id=1, paragraph_index=0, start=start, end=end, replacement=replacement,
                    spaces_only=False)


@pytest.mark.parametrize("start, end, edits, expected", [
    (4, 8, [], (4, 8)),
    (4, 8, [edit(0, 2, "abcd")], (6, 10)),  # before it
    (4, 8, [edit(8, 9, "abcd")], (4, 8)),  # after it
    (4, 8, [edit(5, 6, "")], (4, 7)),  # inside it
    (4, 8, [edit(4, 8, "ab")], (4, 6)),  # the same words
    (4, 8, [edit(2, 6, "a")], (2, 5)),  # over its start: all the new words belong to it
    (4, 8, [edit(6, 10, "abcdef")], (4, 12)),  # over its end
    (4, 8, [edit(0, 1, "abc"), edit(6, 10, "x")], (6, 9)),
    (4, 4, [edit(4, 4, " ")], (4, 5)),  # an insertion there
])
def test_place_after_edits(start, end, edits, expected):
    assert place_after(start, end, edits) == expected


# --- The safety checks --------------------------------------------------------------------

def test_all_safety_checks_passed(check):
    assert safety(result_of(check(paragraph(run("Text"))))) == {
        "same_words": "passed", "same_document": "passed", "checklist_again": "passed"}


def test_changed_word_marks_only_the_place_that_failed(check):
    checked = check(paragraph(run("Section 1")), paragraph(run("Pay  in 30 days, see Section 4")))
    checked.conn.execute("UPDATE findings SET replacement = 'xyz' WHERE quote = 'Section 4'")
    [wrong] = [f.id for f in checked.review().findings if f.quote == "Section 4"]
    [gap] = checked.ids("spacing")
    checked.runs.add(checked.run_id, HistoryEntry(number=1, action="accept", finding_ids=[wrong, gap],
                                                  reviewer="Sam Example", at="2026-12-26T10:00:00+00:00"))
    result = result_of(checked)
    assert result.blocks[1].text == "Pay in 30 days, see Sectionxyz4"
    assert (result.result, marked(result)) == ("blocked", [(wrong, "Sectionxyz4")])
    assert safety(result) == {"same_words": "failed", "same_document": "passed", "checklist_again": "not_run"}


def test_place_that_no_change_explains_is_marked_too(check, monkeypatch):
    checked = check(paragraph(run("First")), paragraph(run("Second")))
    monkeypatch.setattr(service, "corrected_docx", lambda *_: docx_with(
        paragraph(run("First")), paragraph(run("Secund"))))
    assert set(marked(result_of(checked))) == {(None, "Secund")}


def test_the_words_that_changed_are_marked_and_not_the_fix_beside_them(check, monkeypatch):
    def careless(original, edits, fonts):
        document = Document(io.BytesIO(corrected_docx(original, edits, fonts)))
        document.paragraphs[0].runs[1].text = " for Dr Patl now"
        return save(document)

    checked = check(paragraph(run("Pay  in Section 4"), run(" for Dr Patel now")))
    checked.decide("accept", *checked.ids("spacing"))
    monkeypatch.setattr(service, "corrected_docx", careless)
    result = result_of(checked)
    assert marked(result) == [(checked.ids("spacing")[0], "Patl")]


@pytest.mark.parametrize("expected, new, words", [
    ("Dr Patel pays", "Dr Patl pays", "Patl"),
    ("Dr Patel pays", "Mr Patel paid", "Mr Patel paid"),  # from the first change to the last
    ("one two", "one twoo", "twoo"),
    ("aa", "aaa", "aaa"),
    ("one two three", "one three", "three"),  # words are gone: the word that took their place
    ("one two", "one", "one"),  # words are gone at the end: the word before them
    ("one", "", ""),
    ("one two", "one two", ""),
])
def test_changed_words(expected, new, words):
    start, end = changed_words(expected, new)
    assert new[start:end] == words


def test_lost_words_mark_the_whole_paragraph(check, monkeypatch):
    checked = check(paragraph(run("First part")))
    monkeypatch.setattr(service, "corrected_docx", lambda *_: docx_with(paragraph(run("First"))))
    assert set(marked(result_of(checked))) == {(None, "First")}


def test_new_problem_fails_only_the_last_check(check):
    headings = [paragraph(run(text), style="Heading1") for text in ("1. Fees", "2. Payment", "3. Term")]
    checked = check(*headings, ai={"cross_references": [(1, "2. Payment")]})
    checked.decide("replace", *checked.ids(), text="5. Payment")
    result = result_of(checked)
    assert safety(result) == {"same_words": "passed", "same_document": "passed", "checklist_again": "failed"}


def test_problem_caused_by_another_paragraph_marks_its_own(check):
    headings = [paragraph(run(text), style="Heading1") for text in ("1. Fees", "2. Payment", "3. Term")]
    checked = check(*headings, ai={"cross_references": [(1, "2. Payment")]})
    [id] = checked.ids()
    checked.decide("replace", id, text="1. Payment")
    assert (id, "3. Term") in marked(result_of(checked))


def test_file_that_cannot_be_built_shows_the_original(check, monkeypatch):
    def refuse(*_):
        raise CannotEdit("The text is no longer at this place.")

    checked = check(paragraph(run("See Section 4")))
    checked.decide("accept", *checked.ids())
    monkeypatch.setattr(service, "corrected_docx", refuse)
    result = result_of(checked)
    assert (result.result, result.blocks[0].text, result.marks) == ("blocked", "See Section 4", [])
    assert safety(result) == {"same_words": "not_run", "same_document": "failed", "checklist_again": "not_run"}


def broken(*_):
    return b"not a Word file"


def one_paragraph_less(original, edits, fonts):
    document = Document(io.BytesIO(corrected_docx(original, edits, fonts)))
    last = document.paragraphs[-1]._p
    last.getparent().remove(last)
    return save(document)


@pytest.mark.parametrize("build", [broken, one_paragraph_less])
def test_copy_that_is_not_complete_shows_the_original(check, monkeypatch, build):
    checked = check(paragraph(run("First")), paragraph(run("Second")))
    monkeypatch.setattr(service, "corrected_docx", build)
    result = result_of(checked)
    assert [block.text for block in result.blocks] == ["First", "Second"]
    assert safety(result) == {"same_words": "not_run", "same_document": "failed", "checklist_again": "not_run"}
