"""The corrected document, its three checks, and whether it is ready."""
import copy
import hashlib
import io
from pathlib import Path

import correct_one
import pytest
from docx import Document
from docx.oxml.ns import qn
from docx.shared import Pt, RGBColor
from review_setup import Checked
from word_xml import (
    docx_with,
    field,
    in_font,
    inserted,
    link,
    moved_away,
    moved_here,
    paragraph,
    real,
    run,
    run_with,
    save,
    show,
    tracked_format,
)

from docqa.review import service
from docqa.review.models import FontFix, HistoryEntry, TextEdit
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


@pytest.mark.parametrize("name", ["board_minutes_02", "engagement_letter_19", "services_agreement_06"])
def test_accept_all_with_fonts_on_a_sample(check, name):
    checked = check((DEV / f"{name}.docx").read_bytes(), font="arial_10", ai=None)
    fixes = checked.ids(action="accept")
    assert set(checked.ids("font_and_size", "accept")) <= set(fixes)
    assert len(checked.ids("font_and_size", "accept")) > 3
    checked.decide("accept", *fixes)
    result, corrected = download(checked)
    assert result.problems == []
    again = check(corrected, font="arial_10", ai=None)
    assert again.ids(action="accept") == []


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


def fonts_shown(data):
    """The text and font of every run that has text, with bold marked."""
    return [("B" if r.bold else "", r.text.replace("\u00a0", "°"), r.font.name, r.font.size and r.font.size.pt)
            for p in Document(io.BytesIO(data)).paragraphs for r in p.runs if r.text]


@pytest.mark.parametrize("undone", ["font_and_size", "spacing", "defined_terms"])
def test_font_space_and_typed_fix_in_one_paragraph(check, undone):
    checked = check(paragraph(in_font("Georgia", 9, "Pay  "), run("the Provider", bold=True),
                              in_font("Georgia", 9, " now")), ai={"defined_terms": [(0, "the Provider")]})
    [font], [space], [term] = (checked.ids(skill) for skill in ("font_and_size", "spacing", "defined_terms"))
    ids = {"font_and_size": font, "spacing": space, "defined_terms": term}
    checked.decide("accept", font)
    checked.decide("accept", space)
    checked.decide("replace", term, text="the Supplier")

    def expected(without=None):
        look = ("Georgia", 9) if without == "font_and_size" else ("Calibri", 11)
        words = "the Provider" if without == "defined_terms" else "the Supplier"
        return [("", "Pay  " if without == "spacing" else "Pay ", *look), ("B", words, None, None),
                ("", " now", *look)]

    result, corrected = download(checked)
    assert (result.result, fonts_shown(corrected)) == ("ready", expected())
    checked.decide("undo", ids[undone])
    result, corrected = download(checked)
    assert (result.result, fonts_shown(corrected)) == ("draft", expected(without=undone))
    checked.decide("undo", *(id for skill, id in ids.items() if skill != undone))
    assert download(checked)[1] == checked.data


def test_typed_text_in_the_wrong_font_gets_the_right_one(check):
    checked = check(paragraph(in_font("Georgia", 9, "Pay the Provider now")),
                    ai={"defined_terms": [(0, "the Provider")]})
    [font], [term] = checked.ids("font_and_size"), checked.ids("defined_terms")
    checked.decide("replace", term, text="the Supplier")
    checked.decide("accept", font)
    assert fonts_shown(download(checked)[1]) == [("", "Pay the Supplier now", "Calibri", 11)]
    checked.decide("undo", term)
    assert fonts_shown(download(checked)[1]) == [("", "Pay the Provider now", "Calibri", 11)]
    checked.decide("replace", term, text="the Supplier")
    checked.decide("undo", font)
    assert fonts_shown(download(checked)[1]) == [("", "Pay the Supplier now", "Georgia", 9)]


def test_accept_all_skips_what_cannot_be_fixed(check):
    checked = check(paragraph(in_font("Georgia", 9, "First")),
                    paragraph(in_font("Georgia", 9, "Changed "), inserted(run("here"))),
                    paragraph(in_font("Georgia", 9, "See "), field(in_font("Georgia", 9, "clause 4"))),
                    paragraph(in_font("Georgia", 9, "Last")))
    fonts = checked.ids("font_and_size")
    assert checked.ids(action="accept") == [fonts[0], fonts[3]]
    assert checked.review().fixes_per_check == {"font_and_size": 2}
    checked.decide("accept", *checked.ids(action="accept"))
    result, corrected = download(checked)
    assert (result.result, result.problems) == ("draft", [])
    assert [p.runs[0].font.name for p in Document(io.BytesIO(corrected)).paragraphs] == [
        "Calibri", "Georgia", "Georgia", "Calibri"]
    checked.decide("correct_in_word", fonts[1], fonts[2])
    assert download(checked)[0].correct_in_word == [fonts[1], fonts[2]]


def test_bold_line_is_fixed_and_stays_bold(check):
    bold = '<w:rFonts w:ascii="Georgia" w:hAnsi="Georgia"/><w:b/>'
    checked = check(paragraph(run_with(bold, "2. Payment")))
    assert len(checked.ids("heading_styles")) == 1  # it also looks like a heading
    checked.decide("accept", *checked.ids("font_and_size"))
    result, corrected = download(checked)
    assert result.problems == []
    assert fonts_shown(corrected) == [("B", "2. Payment", "Calibri", 11)]


def test_symbol_in_a_fixed_paragraph(check):
    symbol = in_font("Wingdings", 14, "\u00fc")
    checked = check(paragraph(in_font("Georgia", 9, "Agreed "), symbol))
    checked.decide("accept", *checked.ids(action="accept"))
    result, corrected = download(checked)
    assert result.result == "ready"
    assert fonts_shown(corrected) == [("", "Agreed ", "Calibri", 11), ("", "\u00fc", "Wingdings", 14)]


def test_undecided_font_does_not_block(check):
    checked = check(paragraph(in_font("Georgia", 9, "See  Section")))
    checked.decide("accept", *checked.ids("spacing"))
    result, _ = download(checked)
    assert (result.result, result.problems) == ("draft", [])


def test_document_checked_when_sizes_had_decimals(check):
    checked = check(paragraph(in_font("Georgia", 9, "See  Section")))
    [font] = checked.ids("font_and_size")
    words = "Body text is in Georgia 9{} pt; house style is Calibri 11 pt."
    assert checked.finding(font).issue == words.format("")
    checked.conn.execute("UPDATE findings SET issue = ? WHERE id = ?", (words.format(".0"), font))
    assert checked.finding(font).issue == words.format("")
    checked.decide("accept", *checked.ids("spacing"))
    assert download(checked)[0].problems == []  # the wrong font is not a new problem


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


def moved_and_reformatted():
    return [paragraph(run("See Section 4. "), moved_away(run("Pay now."))), paragraph(moved_here(run("Pay now."))),
            paragraph(run_with(tracked_format("rPr"), "See Section 5."))]


def test_moved_and_reformatted_text_is_a_flag_beside_a_fix(check):
    checked = check(*moved_and_reformatted())
    found = [f for f in checked.review().findings if f.skill == "leftover_markup"]
    assert [(f.kind, f.paragraph_index, f.quote) for f in found] == [
        ("flag", 0, "Pay now."), ("flag", 1, "Pay now."), ("flag", 2, "See Section 5.")]
    checked.decide("accept", *checked.ids(action="accept"))
    result, corrected = download(checked)
    assert result.problems == []
    assert result.undecided == [f.id for f in found]
    assert shown(corrected)[2] == "[See Section°5.]"


def test_document_checked_before_moved_text_was_reported(check):
    checked = check(*moved_and_reformatted())
    with checked.conn:
        checked.conn.execute("DELETE FROM findings WHERE skill = 'leftover_markup'")
    checked.decide("accept", *checked.ids(action="accept"))
    assert download(checked)[0].problems == []


def test_command_line_script_writes_a_corrected_file(tmp_path, capsys):
    sample, target = DEV / "engagement_letter_19.docx", tmp_path / "corrected.docx"
    before = sample.read_bytes()
    correct_one.main([str(sample), str(target), "--type", "us"])
    assert "\u00a0" in "".join(p.text for p in Document(target).paragraphs)
    assert "Result: draft" in capsys.readouterr().out
    assert sample.read_bytes() == before
    with pytest.raises(FileExistsError):  # never overwrites a file
        correct_one.main([str(sample), str(target)])


def test_command_line_script_shows_a_font_fix(tmp_path, capsys):
    source, target = tmp_path / "made-up.docx", tmp_path / "corrected.docx"
    source.write_bytes(docx_with(paragraph(run("The fee is due."))))
    correct_one.main([str(source), str(target), "--font", "arial_10"])
    assert "'The fee is due.': Set the wrong text in this paragraph to Arial 10 pt." in capsys.readouterr().out
    assert fonts_shown(target.read_bytes()) == [("", "The fee is due.", "Arial", 10)]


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
    def careless(original, edits, fonts):
        document = Document(io.BytesIO(corrected_docx(original, edits, fonts)))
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


def test_broken_font_fix_blocks_the_download(check, monkeypatch):
    checked = check(paragraph(in_font("Georgia", 9, "See "), run_with("<w:b/>", "the fee")))
    [fix] = checked.ids(action="accept")
    checked.decide("accept", fix)
    assert download(checked)[0].result == "ready"

    def lose_bold(document):
        document.paragraphs[0].runs[1].bold = None

    def change_word(document):
        document.paragraphs[0].runs[1].text = "the sum"

    def change_style(document):
        document.styles["Normal"].font.name = "Arial"

    for change, found_by in [(lose_bold, "same_document"), (change_word, "same_words"),
                             (change_style, "same_document")]:
        def careless(original, edits, fonts, change=change):
            document = Document(io.BytesIO(corrected_docx(original, edits, fonts)))
            change(document)
            return save(document)

        monkeypatch.setattr(service, "corrected_docx", careless)
        result, corrected = download(checked)
        assert (result.result, corrected) == ("blocked", None)
        assert [p.check for p in result.problems] == [found_by]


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


# --- Font fixes: only the font of the accepted runs may differ ----------------------------

FONT_FIX = FontFix(finding_id=1, paragraph_index=0, runs=(0, 1), font="Arial", size=10)
TWO_WRONG = [paragraph(run("Pay ", bold=True), run("the fee"), in_font("Arial", 10, " now")),
             paragraph(run("Not accepted"))]


def test_good_font_fix_passes(check):
    checked = check(*copy.deepcopy(TWO_WRONG), font="arial_10")
    run_ = checked.runs.load(checked.run_id)
    assert [(f.id, f.skill, f.paragraph_index) for f in run_.findings] == [
        (1, "font_and_size", 0), (2, "font_and_size", 1)]
    good = corrected_docx(checked.data, [], [FONT_FIX])
    assert same_words(checked.data, good, []) == []
    assert same_document(checked.data, good, [], [FONT_FIX]) == []
    assert checklist_again(good, [], run_.findings, run_.choices, [FONT_FIX]) == []


def set_font(paragraph_index, run_index, **values):
    def change(document):
        font = document.paragraphs[paragraph_index].runs[run_index].font
        for name, value in values.items():
            setattr(font, name, value)
    return change


def set_colour(document):
    document.paragraphs[0].runs[1].font.color.rgb = RGBColor(255, 0, 0)


def set_theme_font(document):
    document.paragraphs[0].runs[0]._r.rPr.rFonts.set(qn("w:asciiTheme"), "minorHAnsi")


@pytest.mark.parametrize("damage, named", [
    (set_font(0, 0, bold=None), 1),
    (set_colour, 1),
    (set_font(0, 1, superscript=True), 1),
    (set_font(0, 2, name="Georgia"), 1),
    (set_font(0, 2, size=Pt(12)), 1),
    (set_font(0, 0, name="Georgia"), 1),
    (set_font(0, 1, size=Pt(12)), 1),
    (set_theme_font, 1),
    (set_font(1, 0, name="Arial"), None),
], ids=["bold lost", "colour", "superscript", "font of the right run", "size of the right run",
        "another font", "another size", "theme font", "another paragraph"])
def test_damage_next_to_a_font_fix_is_noticed(damage, named):
    original = docx_with(*copy.deepcopy(TWO_WRONG))
    document = Document(io.BytesIO(corrected_docx(original, [], [FONT_FIX])))
    damage(document)
    [problem] = same_document(original, save(document), [], [FONT_FIX])
    assert (problem.check, problem.finding_id) == ("same_document", named)
    assert problem.paragraph_index == (1 if named is None else 0)
    assert ("No accepted change explains this." in problem.message) == (named is None)
    if named:
        assert (problem.start, problem.end) == (0, len("Pay the fee now"))


def test_changed_word_or_style_next_to_a_font_fix_is_noticed():
    original = docx_with(*copy.deepcopy(TWO_WRONG))

    def damaged(change):
        document = Document(io.BytesIO(corrected_docx(original, [], [FONT_FIX])))
        change(document)
        return save(document)

    def change_word(document):
        document.paragraphs[0].runs[1].text = "the sum"

    def change_style(document):
        document.styles["Normal"].font.name = "Arial"

    [problem] = same_words(original, damaged(change_word), [])
    assert (problem.paragraph_index, problem.new_text) == (0, "Pay the sum now")
    assert "No accepted change explains this." in problem.message  # a font fix never explains a word
    [problem] = same_document(original, damaged(change_style), [], [FONT_FIX])
    assert "other than its text" in problem.message


def test_font_fix_and_text_edit_in_one_paragraph_are_told_apart():
    original = docx_with(paragraph(run("Pay  ", bold=True), run("the fee")))
    edits = [edit(2, 3, 5, " ")]
    good = corrected_docx(original, edits, [FONT_FIX])
    assert same_document(original, good, edits, [FONT_FIX]) == []

    def damaged(change):
        document = Document(io.BytesIO(good))
        change(document.paragraphs[0].runs)
        return save(document)

    def lose_bold(runs):
        runs[0].bold = None

    def move_a_letter(runs):
        runs[0].text, runs[1].text = "Pay t", "he fee"

    [problem] = same_document(original, damaged(lose_bold), edits, [FONT_FIX])
    assert problem.finding_id == 1
    [problem] = same_document(original, damaged(move_a_letter), edits, [FONT_FIX])
    assert problem.finding_id == 2


def test_font_fix_that_did_nothing_is_noticed(check):
    checked = check(*copy.deepcopy(TWO_WRONG), font="arial_10")
    run_ = checked.runs.load(checked.run_id)
    [problem] = checklist_again(checked.data, [], run_.findings, run_.choices, [FONT_FIX])
    assert (problem.check, problem.finding_id, problem.paragraph_index) == ("checklist_again", 1, 0)
    assert "The fix is still needed" in problem.message
    assert (problem.start, problem.end) == (0, len("Pay the fee now"))


def test_new_problem_in_a_paragraph_with_a_font_fix_names_it(check):
    checked = check(*copy.deepcopy(TWO_WRONG), font="arial_10")
    run_ = checked.runs.load(checked.run_id)
    document = Document(io.BytesIO(corrected_docx(checked.data, [], [FONT_FIX])))
    document.paragraphs[0].runs[1].text = "the  fee [INSERT DATE]"
    problems = checklist_again(save(document), [], run_.findings, run_.choices, [FONT_FIX])
    assert [p.finding_id for p in problems] == [1, 1]
    assert all("new problem" in p.message for p in problems)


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
