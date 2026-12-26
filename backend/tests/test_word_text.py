"""Changing text inside a Word file, without touching anything else."""
import io
import itertools
import zipfile
from pathlib import Path

import pytest
from docx import Document
from word_xml import (
    FIELD_END,
    FIELD_START,
    TAB,
    control,
    deleted,
    docx_with,
    field,
    inserted,
    link,
    moved_away,
    paragraph,
    real,
    run,
    show,
    simple_field,
    text_box,
)

from docqa.parser import parse_docx
from docqa.review.models import TextEdit
from docqa.review.word_text import (
    CannotEdit,
    apply_edits,
    cannot_edit,
    characters,
    corrected_docx,
    open_fields,
    skeleton,
)

SAMPLES = sorted(Path("data/synthetic").glob("*/*.docx"))


def edit(start, end, replacement, index=0, spaces_only=True):
    return TextEdit(finding_id=1, paragraph_index=index, start=start, end=end,
                    replacement=real(replacement), spaces_only=spaces_only)


def text_of(p):
    return "".join(c.value for c in characters(p))


CASES = {
    "bold": ([run("Section ", bold=True), run(" 4")], [edit(7, 9, "°")], "B[Section°][4]"),
    "link": ([run("see "), link(run("the site ")), run(" now")], [edit(12, 14, " ")],
             "[see ]L[the site][ now]"),
    "tracked insertion": ([run("pay "), inserted(run(" now"))], [edit(3, 5, " ")], "[pay ]I[now]"),
    "insertion first": ([inserted(run("pay ")), run(" now")], [edit(3, 5, " ")], "I[pay][ now]"),
    "one space becomes two": ([run("ends.", bold=True), run(" The")], [edit(5, 6, "  ")],
                              "B[ends.][  The]"),
    "two edits": ([run("Dr.  Smith paid. It")], [edit(3, 5, "°"), edit(16, 17, "  ")],
                  "[Dr.°Smith paid.  It]"),
    "insertion of text": ([run("the "), run("fee", bold=True)],
                          [edit(7, 7, "s", spaces_only=False)], "[the ]B[fees]"),
    "edits that touch": ([run("pay 5  days")], [edit(5, 5, "0", spaces_only=False), edit(5, 7, "°")],
                         "[pay 50°days]"),
    "text before the first letter": ([run("fee", bold=True)], [edit(0, 0, "A ", spaces_only=False)],
                                     "B[A fee]"),
}


@pytest.mark.parametrize("parts, edits, expected", CASES.values(), ids=CASES)
def test_edit_keeps_the_parts(parts, edits, expected):
    for order in itertools.permutations(edits):
        p = paragraph(*parts)
        apply_edits(p, list(order))
        assert show(p) == expected


@pytest.mark.parametrize("parts, edits, expected", CASES.values(), ids=CASES)
def test_only_the_text_changes(parts, edits, expected):
    p = paragraph(*parts)
    before = skeleton(p)
    apply_edits(p, edits)
    assert skeleton(p) == before


def test_skeleton_notices_a_lost_format():
    p = paragraph(run("Section", bold=True))
    before = skeleton(p)
    p.r_lst[0].remove(p.r_lst[0].rPr)
    assert skeleton(p) != before


EVERYTHING = [run("Pay ", bold=True), link(run("here ")), deleted("old"), inserted(run("new ")), TAB,
              field(run("4")), text_box("BOX"), moved_away(run("gone")), control(run("name"))]


def test_characters_match_the_parser(tmp_path):
    path = tmp_path / "everything.docx"
    path.write_bytes(docx_with(paragraph(*EVERYTHING)))
    for source in [*SAMPLES, path]:
        paragraphs = Document(source).paragraphs
        assert [text_of(p._p) for p in paragraphs] == [p.text for p in parse_docx(source).paragraphs]


@pytest.mark.parametrize("part, reason", [
    (field(run("4  5")), "Word fills in this text itself"),
    (simple_field(run("4  5")), "Word fills in this text itself"),
    (text_box("4  5"), "text box"),
    (moved_away(run("4  5")), "moved"),
    (control(run("4  5")), "content control"),
    (run("4") + TAB + TAB + run("5"), "tab or line break"),
], ids=["field", "simple field", "text box", "moved text", "content control", "tab"])
def test_no_edit_where_word_would_lose_it(part, reason):
    p = paragraph(run("x"), part, run("y"))
    before = show(p)
    assert reason in cannot_edit(characters(p)[2:4])
    with pytest.raises(CannotEdit, match=reason):
        apply_edits(p, [edit(2, 4, " ")])
    assert show(p) == before


def test_field_that_started_in_an_earlier_paragraph():
    paragraphs = [paragraph(run("a"), FIELD_START, run("b")), paragraph(run("c  d")),
                  paragraph(run("e"), FIELD_END, run("f  g")), paragraph(run("h"))]
    assert open_fields(paragraphs) == [0, 1, 1, 0]
    with pytest.raises(CannotEdit, match="Word fills in"):
        apply_edits(paragraphs[1], [edit(1, 3, " ")], fields_open=1)
    apply_edits(paragraphs[2], [edit(2, 4, " ")], fields_open=1)  # after the field ends
    assert text_of(paragraphs[2]) == "ef g"


def test_a_link_is_never_emptied():
    p = paragraph(run("see "), link(run("this")), run(" page"))
    with pytest.raises(CannotEdit, match="link"):
        apply_edits(p, [edit(3, 8, "", spaces_only=False)])
    assert text_of(p) == "see this page"


def test_only_document_xml_changes():
    document = Document(SAMPLES[0])
    out = io.BytesIO()
    document.save(out)
    original = out.getvalue()
    index, p = next((i, p) for i, p in enumerate(document.paragraphs) if " " in p.text)
    gap = p.text.index(" ")
    corrected = corrected_docx(original, [edit(gap, gap + 1, "°", index=index)])

    before, after = (zipfile.ZipFile(io.BytesIO(data)) for data in (original, corrected))
    assert before.namelist() == after.namelist()
    assert [n for n in before.namelist() if before.read(n) != after.read(n)] == ["word/document.xml"]
    texts = [p.text for p in Document(io.BytesIO(corrected)).paragraphs]
    assert texts[index] == p.text[:gap] + "\u00a0" + p.text[gap + 1:]
    assert texts[:index] + texts[index + 1:] == [
        q.text for i, q in enumerate(document.paragraphs) if i != index]


def test_no_edits_gives_the_original_bytes():
    original = SAMPLES[0].read_bytes()
    assert corrected_docx(original, []) == original
