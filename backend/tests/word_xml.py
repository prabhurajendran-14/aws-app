"""Small pieces of Word XML for the review tests.

In the example text, ° is a non-breaking space. show() writes a paragraph as its parts:
[plain]B[bold]L[link]I[tracked insertion].
"""
import io

from docx import Document
from docx.oxml import parse_xml
from docx.oxml.ns import nsdecls, qn

W = nsdecls("w")
BOLD = "<w:rPr><w:b/></w:rPr>"


def real(text):
    return text.replace("°", "\u00a0")


def run(text, bold=False):
    return f'<w:r>{BOLD if bold else ""}<w:t xml:space="preserve">{real(text)}</w:t></w:r>'


def run_with(properties, text):
    """A run with any formatting: the XML inside its w:rPr."""
    return f'<w:r><w:rPr>{properties}</w:rPr><w:t xml:space="preserve">{real(text)}</w:t></w:r>'


def in_font(name, points, text):
    return run_with(f'<w:rFonts w:ascii="{name}" w:hAnsi="{name}"/><w:sz w:val="{round(points * 2)}"/>', text)


def link(*runs):
    return f'<w:hyperlink w:anchor="target">{"".join(runs)}</w:hyperlink>'


def inserted(*runs):
    return f'<w:ins w:id="7" w:author="Reviewer">{"".join(runs)}</w:ins>'


def deleted(text):
    return f'<w:del w:id="8" w:author="Reviewer"><w:r><w:delText>{text}</w:delText></w:r></w:del>'


def moved_away(*runs):
    return f'<w:moveFrom w:id="9" w:author="Reviewer">{"".join(runs)}</w:moveFrom>'


def moved_here(*runs):
    return moved_away(*runs).replace("moveFrom", "moveTo")


def tracked_format(kind):
    old = "<w:rPr><w:b/></w:rPr>" if kind == "rPr" else "<w:pPr/>"
    return f'<w:{kind}Change w:id="3" w:author="Reviewer">{old}</w:{kind}Change>'


def control(*runs):
    return f'<w:sdt><w:sdtContent>{"".join(runs)}</w:sdtContent></w:sdt>'


def block_control(*texts):
    """A content control around whole paragraphs."""
    paragraphs = "".join(f"<w:p>{run(text)}</w:p>" for text in texts)
    return parse_xml(f"<w:sdt {W}><w:sdtContent>{paragraphs}</w:sdtContent></w:sdt>")


def built_in_control(gallery, text):
    """A block control that Word made from one of its galleries, such as "Table of Contents"."""
    element = block_control(text)
    element.insert(0, parse_xml(f'<w:sdtPr {W}><w:docPartObj><w:docPartGallery w:val="{gallery}"/>'
                                '<w:docPartUnique/></w:docPartObj></w:sdtPr>'))
    return element


FIELD_START = ('<w:r><w:fldChar w:fldCharType="begin"/></w:r><w:r><w:instrText> REF _x </w:instrText></w:r>'
               '<w:r><w:fldChar w:fldCharType="separate"/></w:r>')
FIELD_END = '<w:r><w:fldChar w:fldCharType="end"/></w:r>'


def field(*runs):
    return FIELD_START + "".join(runs) + FIELD_END


def simple_field(*runs):
    return f'<w:fldSimple w:instr="REF _x">{"".join(runs)}</w:fldSimple>'


def text_box(text):
    return f"<w:r><w:pict><w:txbxContent><w:p>{run(text)}</w:p></w:txbxContent></w:pict></w:r>"


TAB = "<w:r><w:tab/></w:r>"


def paragraph(*parts, style=None):
    properties = f'<w:pPr><w:pStyle w:val="{style}"/></w:pPr>' if style else ""
    return parse_xml(f"<w:p {W}>{properties}{''.join(parts)}</w:p>")


def show(p):
    shown = ""
    for r in p.iter(qn("w:r")):
        parent = r.getparent().tag
        if parent == qn("w:del"):
            continue
        mark = "B" if r.find(f"{qn('w:rPr')}/{qn('w:b')}") is not None else ""
        mark += {qn("w:hyperlink"): "L", qn("w:ins"): "I"}.get(parent, "")
        shown += f"{mark}[{r.text}]"
    return shown.replace("\u00a0", "°")


def save(document):
    out = io.BytesIO()
    document.save(out)
    return out.getvalue()


def docx_with(*elements):
    """The bytes of a Calibri 11 document whose body holds these elements."""
    document = Document()
    document.styles["Normal"].font.name = "Calibri"
    document.styles["Normal"].font.size = 11 * 12700
    body = document.element.body
    for element in elements:
        body.insert(len(body) - 1, element)  # the last child holds the page settings
    return save(document)
