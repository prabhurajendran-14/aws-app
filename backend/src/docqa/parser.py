"""Turn a .docx file into a Document model.

python-docx covers most of what we need, but it has no API for tracked changes,
so those are read from the underlying XML (w:ins, w:del, w:moveFrom, w:moveTo, w:rPrChange and
w:pPrChange elements).
"""
from __future__ import annotations

from itertools import groupby
from pathlib import Path

from docx.oxml.ns import qn
from docx.text.run import Run as DocxRun

from docqa.fonts import FontReader
from docqa.models import Document, DocumentMeta, Paragraph, Run
from docqa.review.word_text import visible_runs
from docqa.word_file import open_word


def heading_level(style_name: str) -> int | None:
    if style_name == "Title":
        return 0
    if style_name.startswith("Heading "):
        number = style_name.removeprefix("Heading ")
        if number.isdigit():
            return int(number)
    return None


def style_is_bold(style) -> bool:
    """Walk up the style chain (style, its base style, ...) until bold is set on or off."""
    seen = set()  # styles in a damaged file can be based on each other
    while style is not None and style.style_id not in seen:
        if style.font.bold is not None:
            return style.font.bold
        seen.add(style.style_id)
        style = style.base_style
    return False


def read_run(r_element, docx_paragraph, fonts: FontReader) -> Run:
    run = DocxRun(r_element, docx_paragraph)
    direct = fonts.read(r_element.rPr)
    character = fonts.of_style(r_element.style)
    font = fonts.of_run(r_element, docx_paragraph._p)
    return Run(
        text=run.text,
        font_name=font.name or None,  # an unreadable name becomes None
        font_size=font.size,
        direct_font_name=direct.name or None,
        direct_font_size=direct.size,
        character_style=fonts.character_style_name(r_element),
        character_style_font_name=character.name or None,
        character_style_font_size=character.size,
        bold=run.bold if run.bold is not None else style_is_bold(docx_paragraph.style),
        highlight=run.font.highlight_color is not None,
        inserted=r_element.getparent().tag == qn("w:ins"),
    )


def text_of(runs: list[Run]) -> str:
    """The runs' text joined. python-docx has already turned tabs, line breaks and
    non-breaking hyphens into characters, so the text matches the runs exactly."""
    return "".join(run.text for run in runs)


def reformatted_text(p, runs: list[Run]) -> list[str]:
    """Each stretch of text with a tracked formatting change, or the whole text when the change is
    to the paragraph, such as its indent. runs are the paragraph's visible runs."""
    if p.find(f"{qn('w:pPr')}/{qn('w:pPrChange')}") is not None:
        return [text_of(runs)]
    changed = [r.find(f"{qn('w:rPr')}/{qn('w:rPrChange')}") is not None for r in visible_runs(p)]
    return [text_of([run for run, _ in group])
            for is_changed, group in groupby(zip(runs, changed, strict=True), key=lambda pair: pair[1])
            if is_changed]


def read_paragraph(index: int, docx_paragraph, comment_text: dict[int, str],
                   fonts: FontReader) -> Paragraph:
    p = docx_paragraph._p

    runs = [read_run(r, docx_paragraph, fonts) for r in visible_runs(p)]

    def texts_in(tag: str) -> list[str]:
        return [text_of([read_run(r, docx_paragraph, fonts) for r in change.iter(qn("w:r"))])
                for change in p.iter(qn(tag))]

    comment_ids = {int(el.get(qn("w:id"))) for el in p.iter(qn("w:commentRangeStart"))}
    comment_ids |= {int(el.get(qn("w:id"))) for el in p.iter(qn("w:commentReference"))}

    style = docx_paragraph.style
    style_name = style.name if style is not None else "Normal"
    style_font = fonts.of_paragraph(p)
    return Paragraph(
        index=index,
        text=text_of(runs),
        style=style_name,
        style_font_name=style_font.name or None,
        style_font_size=style_font.size,
        heading_level=heading_level(style_name),
        runs=runs,
        inserted_text=texts_in("w:ins"),
        deleted_text=["".join(t.text or "" for t in d.iter(qn("w:delText"))) for d in p.iter(qn("w:del"))],
        moved_away_text=texts_in("w:moveFrom"),
        moved_here_text=texts_in("w:moveTo"),
        reformatted_text=reformatted_text(p, runs),
        comments=[comment_text.get(i, "") for i in sorted(comment_ids)],
    )


def is_table_of_contents(control) -> bool:
    """Whether Word made this content control from its gallery of tables of contents."""
    gallery = control.find("/".join(qn(tag) for tag in ("w:sdtPr", "w:docPartObj", "w:docPartGallery")))
    return gallery is not None and gallery.get(qn("w:val")) == "Table of Contents"


def parse_docx(path: str | Path) -> Document:
    path = Path(path)
    with open_word(path) as docx:
        return read_document(docx, path.name)


def read_document(docx, name: str) -> Document:
    """The Document model of an open python-docx document."""
    comment_text = {comment.comment_id: comment.text for comment in docx.comments}
    fonts = FontReader(docx)
    paragraphs = [read_paragraph(i, p, comment_text, fonts) for i, p in enumerate(docx.paragraphs)]
    controls = [is_table_of_contents(control) for control in docx.element.body.findall(qn("w:sdt"))]
    tables = [[[cell.text for cell in row.cells] for row in table.rows] for table in docx.tables]

    meta = DocumentMeta(
        title=docx.core_properties.title or None,
        author=docx.core_properties.author or None,
        paragraph_count=len(paragraphs),
        table_count=len(tables),
        word_count=sum(len(p.text.split()) for p in paragraphs),
        unreadable_font_count=sum(p.is_body and p.has_unreadable_font for p in paragraphs),
        form_field_count=controls.count(False),
        has_table_of_contents=any(controls),
    )
    return Document(name=name, paragraphs=paragraphs, tables=tables, meta=meta)
