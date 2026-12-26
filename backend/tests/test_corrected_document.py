"""The corrected document, its three checks, and whether it is ready."""
import hashlib
import io
from pathlib import Path

import correct_one
import pytest
from docx import Document
from docx.oxml.ns import qn
from review_setup import Checked
from word_xml import docx_with, inserted, link, paragraph, real, run, save, show

from docqa.review import service
from docqa.review.models import HistoryEntry, TextEdit
from docqa.review.safety import checklist_again, same_document, same_words
from docqa.review.word_text import corrected_docx

DEV = Path("data/synthetic/dev")
MIXED = [run("Pay ", bold=True), run("Dr. Smith (a) the fee within "), run("30", bold=True), run(" days.")]


@pytest.fixture
def check(tmp_path):
    made = []

    def _check(*paragraphs, **options):
        data = paragraphs[0] if isinstance(paragraphs[0], bytes) else docx_with(*paragraphs)
        folder = tmp_path / str(len(made))
        folder.mkdir()
        made.append(Checked(folder, data, **options))
        return made[-1]
    yield _check
    for checked in made:
        checked.conn.close()


def download(checked):
    return checked.service.corrected(checked.run_id)


def shown(data):
    """Every paragraph as its parts, with bold, links and insertions marked."""
    return [show(p._p) for p in Document(io.BytesIO(data)).paragraphs]


def decide_everything(checked):
    checked.decide("accept", *checked.ids(action="accept"))
    if flags := checked.ids(action="not_a_problem"):
        checked.decide("not_a_problem", *flags)


# --- Accept, undo and the original ----------------------------------------------------

@pytest.mark.parametrize("name", ["board_minutes_02", "engagement_letter_19", "services_agreement_06"])
@pytest.mark.parametrize("document_type", ["us", "european"])
def test_accept_all_on_a_sample(check, name, document_type):
    checked = check((DEV / f"{name}.docx").read_bytes(), document_type=document_type, ai=None)
    fixes = checked.ids(action="accept")
    checked.decide("accept", *fixes)
    result, corrected = download(checked)
    assert fixes and result.problems == []
    assert corrected != checked.data

    again = check(corrected, document_type=document_type, ai=None)
    assert again.ids(action="accept") == []  # nothing left to fix


def test_accept_all_then_undo_all(check):
    original = docx_with(paragraph(*MIXED), paragraph(run("See  Section 4")))
    checked = check(original)
    fixes = checked.ids(action="accept")
    checked.decide("accept", *fixes)
    _, corrected = download(checked)
    assert shown(corrected) == ["B[Pay ][Dr.°Smith (a)°the fee within ]B[30][°days.]", "[See Section°4]"]

    checked.decide("undo", *fixes)
    _, undone = download(checked)
    assert shown(undone) == shown(original)
    assert undone == original


def test_undo_one_of_two_fixes_in_a_paragraph(check):
    checked = check(paragraph(run("See Section 4 within 30 days")))
    first, second = checked.ids(action="accept")
    checked.decide("accept", first, second)
    checked.decide("undo", first)
    assert shown(download(checked)[1]) == ["[See Section 4 within 30°days]"]
    checked.decide("accept", first)
    checked.decide("undo", second)
    assert shown(download(checked)[1]) == ["[See Section°4 within 30 days]"]


def test_fixes_next_to_each_other(check):
    checked = check(paragraph(run("Ask Dr. Smith (a) the fee")))
    name, label = checked.ids(action="accept")
    checked.decide("accept", name, label)
    result, corrected = download(checked)
    assert result.result == "ready"
    assert shown(corrected) == ["[Ask Dr.°Smith (a)°the fee]"]
    checked.decide("undo", name)
    assert shown(download(checked)[1]) == ["[Ask Dr. Smith (a)°the fee]"]
    checked.decide("accept", name)
    checked.decide("undo", label)
    assert shown(download(checked)[1]) == ["[Ask Dr.°Smith (a) the fee]"]


def test_original_file_is_never_changed(check):
    checked = check((DEV / "engagement_letter_19.docx").read_bytes(), ai=None)
    saved_file = checked.originals.folder / f"{checked.run_id}.docx"

    def digests():
        return [hashlib.sha256(path.read_bytes()).hexdigest() for path in (checked.path, saved_file)]

    before = digests()
    assert before == [hashlib.sha256(checked.data).hexdigest()] * 2
    fixes = checked.ids(action="accept")
    for step in (lambda: checked.decide("accept", *fixes), lambda: download(checked),
                 lambda: checked.decide("undo", *fixes), lambda: download(checked)):
        step()
        assert digests() == before
    assert [path.name for path in checked.originals.folder.iterdir()] == [saved_file.name]  # no copy is kept


def test_bold_link_and_insertion_survive(check):
    checked = check(paragraph(run("See Section ", bold=True), run(" 4 on "), link(run("the site ")), run(" and "),
                              inserted(run(" pay now"))))
    checked.decide("accept", *checked.ids(action="accept"))
    result, corrected = download(checked)
    assert result.problems == []
    assert result.undecided == checked.ids("leftover_markup")  # the tracked insertion itself
    assert shown(corrected) == ["B[See Section°][4 on ]L[the site][ and ]I[pay now]"]
    [p] = Document(io.BytesIO(corrected)).paragraphs
    assert p._p.find(qn("w:hyperlink")).get(qn("w:anchor")) == "target"
    assert p._p.find(qn("w:ins")).get(qn("w:author")) == "Reviewer"


def test_command_line_script_writes_a_corrected_file(tmp_path, capsys):
    sample, target = DEV / "engagement_letter_19.docx", tmp_path / "corrected.docx"
    before = sample.read_bytes()
    correct_one.main([str(sample), str(target), "--type", "us"])
    assert "\u00a0" in "".join(p.text for p in Document(target).paragraphs)
    assert "Result: draft" in capsys.readouterr().out
    assert sample.read_bytes() == before
    with pytest.raises(FileExistsError):  # never overwrites a file
        correct_one.main([str(sample), str(target)])


def test_typed_text_is_in_the_corrected_document(check):
    checked = check(paragraph(run("Pay "), run("the Provider", bold=True), run(" now")),
                    ai={"defined_terms": [(0, "the Provider")]})
    checked.decide("replace", *checked.ids(), text="the Supplier")
    result, corrected = download(checked)
    assert (result.result, shown(corrected)) == ("ready", ["[Pay ]B[the Supplier][ now]"])


# --- What blocks a download -------------------------------------------------------------

def test_changed_word_blocks_the_download(check):
    checked = check(paragraph(run("First.")), paragraph(run("See Section 4")))
    [fix] = checked.ids(action="accept")
    checked.conn.execute("UPDATE findings SET replacement = 'x'")
    checked.runs.add(checked.run_id, HistoryEntry(number=1, action="accept", finding_ids=[fix],
                                                  reviewer="Sam Example", at="2026-12-26T10:00:00+00:00"))
    result, corrected = download(checked)
    assert (result.result, corrected) == ("blocked", None)
    [problem] = result.problems
    assert problem.check == "same_words" and problem.finding_id == fix
    assert (problem.paragraph_index, problem.start, problem.end) == (1, 11, 12)
    assert (problem.original_text, problem.new_text) == ("See Section 4", "See Sectionx4")


def edit(id, start, end, replacement, paragraph_index=0, spaces_only=True):
    return TextEdit(finding_id=id, paragraph_index=paragraph_index, start=start, end=end,
                    replacement=real(replacement), spaces_only=spaces_only)


def test_same_words_names_the_fix_at_the_first_difference():
    original = docx_with(paragraph(run("See Section 4 within 30 days")))
    edits = [edit(1, 11, 12, "°"), edit(2, 23, 24, "°")]
    assert same_words(original, corrected_docx(original, edits), edits) == []
    wrong = corrected_docx(original, [edits[0], edit(2, 23, 24, "-", spaces_only=False)])
    [problem] = same_words(original, wrong, edits)
    assert (problem.finding_id, problem.start, problem.end) == (2, 23, 24)
    assert problem.new_text == real("See Section°4 within 30-days")


def test_change_that_no_fix_explains():
    original = docx_with(paragraph(run("First")), paragraph(run("Second")))
    [problem] = same_words(original, docx_with(paragraph(run("First")), paragraph(run("Secund"))), [])
    assert (problem.finding_id, problem.paragraph_index, problem.start) == (None, 1, 3)
    assert "No accepted change explains this." in problem.message


def test_lost_bold_blocks_the_download(check, monkeypatch):
    def careless(original, edits):
        document = Document(io.BytesIO(corrected_docx(original, edits)))
        for bold in list(document.element.body.iter(qn("w:b"))):
            bold.getparent().remove(bold)
        return save(document)

    checked = check(paragraph(run("See Section ", bold=True), run(" 4")))
    [fix] = checked.ids(action="accept")
    checked.decide("accept", fix)
    monkeypatch.setattr(service, "corrected_docx", careless)
    result, corrected = download(checked)
    assert (result.result, corrected) == ("blocked", None)
    [problem] = result.problems
    assert (problem.check, problem.finding_id, problem.paragraph_index) == ("same_document", fix, 0)


def test_damage_outside_the_fixes_is_noticed():
    first, second = paragraph(run("See Section 4")), paragraph(run("Bold", bold=True))
    table = Document().add_table(rows=1, cols=1)
    table.cell(0, 0).text = "cell"
    original = docx_with(first, second, table._tbl)
    edits = [edit(1, 11, 12, "°")]
    good = corrected_docx(original, edits)
    assert same_document(original, good, edits) == []

    def damaged(change):
        document = Document(io.BytesIO(good))
        change(document)
        return save(document)

    def lose_bold(document):
        document.paragraphs[1].runs[0].bold = None

    def change_cell(document):
        document.tables[0].cell(0, 0).text = "other"

    def remove_table(document):
        document.tables[0]._tbl.getparent().remove(document.tables[0]._tbl)

    def change_style(document):
        document.styles["Normal"].font.name = "Arial"

    for change, message in [(lose_bold, "formatting"), (change_cell, "table"), (remove_table, "number of"),
                            (change_style, "other than its text")]:
        [problem] = same_document(original, damaged(change), edits)
        assert message in problem.message
    [problem] = same_document(original, b"not a Word file", edits)
    assert "does not open" in problem.message


def test_new_problem_blocks_the_download(check):
    checked = check(*(paragraph(run(text), style="Heading1") for text in ("1. Fees", "2. Payment", "3. Term")),
                    ai={"cross_references": [(1, "2. Payment")]})
    [id] = checked.ids()
    checked.decide("replace", id, text="5. Payment")
    result, corrected = download(checked)
    assert (result.result, corrected) == ("blocked", None)
    assert {(p.check, p.finding_id) for p in result.problems} == {("checklist_again", id)}
    assert "Numbering jumps from 1 to 5." in result.problems[0].message
    checked.decide("undo", id)
    assert download(checked)[0].result == "draft"


def test_fix_that_is_still_needed_is_noticed(check):
    checked = check(paragraph(run("See Section 4 within 30 days")))
    run_, edits = checked.runs.load(checked.run_id), [edit(1, 11, 12, "°"), edit(2, 23, 24, "°")]
    good = corrected_docx(checked.data, edits)
    assert checklist_again(good, edits, run_.findings, run_.choices) == []
    [problem] = checklist_again(corrected_docx(checked.data, edits[:1]), edits, run_.findings, run_.choices)
    assert (problem.finding_id, problem.paragraph_index, problem.start) == (2, 0, 23)
    assert "still" in problem.message


def test_problems_left_alone_are_not_new(check):
    checked = check(paragraph(run("Pay  30 days after  Section 4 [INSERT  DATE] and [INSERT  DATE]")))
    for fix in checked.ids(action="accept"):  # one at a time, with all the others still open
        checked.decide("accept", fix)
        assert download(checked)[0].problems == []
        checked.decide("undo", fix)


# --- Ready or draft ------------------------------------------------------------------------

def test_ready_needs_every_decision(check):
    checked = check(paragraph(run("See Section 4 [INSERT DATE]")))
    [flag], [fix] = checked.ids("placeholders"), checked.ids("non_breaking_spaces")
    result, corrected = download(checked)
    assert (result.result, result.undecided) == ("draft", [flag, fix])
    assert corrected == checked.data  # a draft can be downloaded
    checked.decide("reject", fix)
    assert download(checked)[0].undecided == [flag]
    checked.decide("correct_in_word", flag)
    result, _ = download(checked)
    assert (result.result, result.undecided, result.correct_in_word) == ("ready", [], [flag])
    assert "Tables are not checked." in result.not_checked


def test_check_that_did_not_run_means_draft(check):
    checked = check(paragraph(run("See Section 4")), ai=None)
    decide_everything(checked)
    result, corrected = download(checked)
    assert (result.result, result.undecided) == ("draft", [])
    assert set(result.checks_not_run) == {"defined_terms", "cross_references", "party_names"}
    assert corrected is not None


def test_nothing_found_is_ready(check):
    result, corrected = download(check(paragraph(run("The fee is due."))))
    assert (result.result, result.problems, result.undecided) == ("ready", [], [])
    assert shown(corrected) == ["[The fee is due.]"]
