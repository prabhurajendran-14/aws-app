"""Turn a .docx file into a Document model.

python-docx covers most of what we need, but it has no API for tracked changes,
so those are read from the underlying XML (w:ins and w:del elements).
"""
from __future__ import annotations

from pathlib import Path

from docx import Document as open_docx
from docx.oxml.ns import qn
from docx.text.run import Run as DocxRun

from docqa.models import Document, DocumentMeta, Paragraph, Run


def heading_level(style_name: str) -> int | None:
    if style_name == "Title":
        return 0
    if style_name.startswith("Heading "):
        number = style_name.removeprefix("Heading ")
        if number.isdigit():
            return int(number)
    return None


def style_value(style, attribute: str):
    """Walk up the style chain (style, its base style, ...) until a value is set."""
    while style is not None:
        value = getattr(style.font, attribute)
        if value is not None:
            return value
        style = style.base_style
    return None


def read_run(r_element, docx_paragraph) -> Run:
    run = DocxRun(r_element, docx_paragraph)
    style = docx_paragraph.style

    font_name = run.font.name or style_value(style, "name")
    direct_size = run.font.size
    size = direct_size or style_value(style, "size")
    bold = run.bold if run.bold is not None else bool(style_value(style, "bold"))

    return Run(
        text=run.text,
        font_name=font_name,
        font_size=size.pt if size is not None else None,
        direct_font_name=run.font.name,
        direct_font_size=direct_size.pt if direct_size is not None else None,
        bold=bold,
        highlight=run.font.highlight_color is not None,
        inserted=r_element.getparent().tag == qn("w:ins"),
    )


def text_of(runs: list[Run]) -> str:
    """The runs' text joined. python-docx has already turned tabs, line breaks and
    non-breaking hyphens into characters, so the text matches the runs exactly."""
    return "".join(run.text for run in runs)


def read_paragraph(index: int, docx_paragraph, comment_text: dict[int, str]) -> Paragraph:
    p = docx_paragraph._p

    # Every run except those inside a tracked deletion (deleted text uses w:delText).
    runs = [
        read_run(r, docx_paragraph)
        for r in p.iter(qn("w:r"))
        if r.getparent().tag != qn("w:del")
    ]

    comment_ids = {int(el.get(qn("w:id"))) for el in p.iter(qn("w:commentRangeStart"))}
    comment_ids |= {int(el.get(qn("w:id"))) for el in p.iter(qn("w:commentReference"))}

    style = docx_paragraph.style
    style_name = style.name if style is not None else "Normal"
    style_size = style_value(style, "size")
    return Paragraph(
        index=index,
        text=text_of(runs),
        style=style_name,
        style_font_name=style_value(style, "name"),
        style_font_size=style_size.pt if style_size is not None else None,
        heading_level=heading_level(style_name),
        runs=runs,
        inserted_text=[text_of([read_run(r, docx_paragraph) for r in ins.iter(qn("w:r"))])
                       for ins in p.iter(qn("w:ins"))],
        deleted_text=["".join(t.text or "" for t in d.iter(qn("w:delText"))) for d in p.iter(qn("w:del"))],
        comments=[comment_text.get(i, "") for i in sorted(comment_ids)],
    )


def parse_docx(path: str | Path) -> Document:
    path = Path(path)
    docx = open_docx(path)

    comment_text = {comment.comment_id: comment.text for comment in docx.comments}
    paragraphs = [read_paragraph(i, p, comment_text) for i, p in enumerate(docx.paragraphs)]
    tables = [[[cell.text for cell in row.cells] for row in table.rows] for table in docx.tables]

    meta = DocumentMeta(
        title=docx.core_properties.title or None,
        author=docx.core_properties.author or None,
        paragraph_count=len(paragraphs),
        table_count=len(tables),
        word_count=sum(len(p.text.split()) for p in paragraphs),
    )
    return Document(name=path.name, paragraphs=paragraphs, tables=tables, meta=meta)
