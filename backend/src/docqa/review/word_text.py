"""Read and change the text inside a Word file.

A text edit only touches the characters inside existing w:t elements, and a font fix only sets
the font name and size of existing runs. Runs, links, tracked changes and other formatting are
never rebuilt, so they cannot get lost.
"""
from __future__ import annotations

import copy
import io
import zipfile
from collections import defaultdict
from collections.abc import Collection, Iterable, Iterator, Sequence
from typing import Literal, NamedTuple

from docx.oxml.ns import qn
from docx.shared import Pt
from lxml import etree

from docqa.review.models import FontFix, TextEdit
from docqa.word_file import open_word

DOCUMENT_XML = "word/document.xml"
TEXT = qn("w:t")
RUN = qn("w:r")
FIELD_CHAR = qn("w:fldChar")
SIMPLE_FIELD = qn("w:fldSimple")
LINK = qn("w:hyperlink")
SPACE = qn("xml:space")
FONT_NAMES = tuple(qn(f"w:{name}") for name in ("ascii", "hAnsi", "cs"))
THEME_FONTS = tuple(qn(f"w:{name}") for name in ("asciiTheme", "hAnsiTheme", "cstheme"))
SIZE_CS = qn("w:szCs")  # the size of complex scripts, such as Arabic
# The parts of a run that python-docx turns into text.
TEXT_PARTS = {TEXT, *(qn(tag) for tag in ("w:br", "w:cr", "w:noBreakHyphen", "w:ptab", "w:tab"))}

Container = Literal["plain", "link", "insertion", "text box", "moved text", "content control", "other"]
CONTAINERS: dict[str, Container] = {
    LINK: "link",
    qn("w:ins"): "insertion",
    qn("w:txbxContent"): "text box",
    qn("w:moveFrom"): "moved text",
    qn("w:moveTo"): "moved text",
    qn("w:sdtContent"): "content control",
}
EDITABLE = ("plain", "link", "insertion")
REASONS = {
    "text box": "This text is in a text box.",
    "moved text": "This text was moved with tracked changes.",
    "content control": "This text is in a content control.",
    "other": "This text is in a part of the document that the app cannot change.",
}


class CannotEdit(Exception):
    """The text cannot be changed safely. The message is safe to show to the user."""


class Character(NamedTuple):  # a tuple, because a long document has very many of them
    value: str
    run: int  # which visible run of the paragraph
    element: etree._Element | None  # the w:t it is in, None for a tab, line break or hyphen element
    offset: int  # position inside the element
    container: Container
    in_field: bool


def visible_runs(p) -> list:
    """Every run except those inside a tracked deletion (deleted text uses w:delText)."""
    return [r for r in p.iter(RUN) if r.getparent().tag != qn("w:del")]


def text_of(p) -> str:
    """The visible text, the same as Paragraph.text."""
    return "".join(run.text for run in visible_runs(p))


def ancestors(element, p) -> Iterator[str]:
    """The tags between an element and its paragraph, innermost first."""
    for parent in element.iterancestors():
        if parent is p:
            return
        yield parent.tag


def container_of(tags: list[str]) -> Container:
    known = [CONTAINERS[tag] for tag in tags if tag in CONTAINERS]
    for container in known:
        if container not in EDITABLE:
            return container
    if any(tag not in CONTAINERS and tag != SIMPLE_FIELD for tag in tags):
        return "other"
    return known[0] if known else "plain"


def field_step(element) -> int:
    return {"begin": 1, "end": -1}.get(element.get(qn("w:fldCharType")), 0)


def characters(p, fields_open: int = 0) -> list[Character]:
    """The paragraph's visible text, each character with the place it comes from."""
    run_numbers = {r: number for number, r in enumerate(visible_runs(p))}
    found = []
    for r in p.iter(RUN):
        fields_open += sum(field_step(mark) for mark in r.findall(FIELD_CHAR))
        if r not in run_numbers:
            continue
        tags = list(ancestors(r, p))
        container = container_of(tags)
        in_field = fields_open > 0 or SIMPLE_FIELD in tags
        for part in r:
            if part.tag not in TEXT_PARTS:
                continue
            element = part if part.tag == TEXT else None
            found += [Character(value, run_numbers[r], element, offset, container, in_field)
                      for offset, value in enumerate(str(part))]
    return found


def open_fields(paragraphs: Iterable) -> list[int]:
    """How many Word fields are still open where each paragraph starts. A field, such as a
    table of contents, can run over several paragraphs."""
    depths, depth = [], 0
    for p in paragraphs:
        depths.append(depth)
        depth += sum(field_step(mark) for mark in p.iter(FIELD_CHAR))
    return depths


def cannot_reach(char: Character) -> str | None:
    """Why the app cannot change anything at this place, or None."""
    if char.in_field:
        return "Word fills in this text itself, so it would undo the change."
    if char.container not in EDITABLE:
        return REASONS[char.container]
    return None


def cannot_edit(chars: Sequence[Character]) -> str | None:
    """Why these characters cannot be changed, or None."""
    for char in chars:
        if reason := cannot_reach(char):
            return reason
        if char.element is None:
            return "This text contains a tab or line break, or a special hyphen."
    return None


def home_of(edit: TextEdit, chars: list[Character]) -> tuple[Character, int]:
    """The character whose element receives the new text, and the offset there."""
    if edit.start == edit.end:  # an insertion takes the formatting of the character before it
        if edit.start > 0:
            before = chars[edit.start - 1]
            return before, before.offset + 1
        return chars[0], 0
    touched = chars[edit.start:edit.end]
    home = touched[0]
    if edit.spaces_only:  # keep the space out of a link or tracked insertion where possible
        home = next((char for char in touched if char.container == "plain"), home)
    return home, home.offset


def apply_edits(p, edits: Sequence[TextEdit], fields_open: int = 0) -> None:
    """Change the paragraph. Raises CannotEdit, with nothing changed, if any edit is not safe."""
    chars = characters(p, fields_open)
    removed: dict[etree._Element, set[int]] = defaultdict(set)
    added: dict[etree._Element, dict[int, str]] = defaultdict(dict)
    for edit in sorted(edits, key=lambda edit: (edit.start, edit.end)):
        if not 0 <= edit.start <= edit.end <= len(chars) or not chars:
            raise CannotEdit("The text is no longer at this place.")
        home, offset = home_of(edit, chars)
        touched = chars[edit.start:edit.end]
        if reason := cannot_edit([home, *touched]):
            raise CannotEdit(reason)
        for char in touched:
            removed[char.element].add(char.offset)
        added[home.element][offset] = added[home.element].get(offset, "") + edit.replacement

    texts = {}
    for element in {**removed, **added}:
        old = element.text or ""
        texts[element] = "".join(
            added[element].get(i, "") + ("" if i in removed[element] else old[i:i + 1])
            for i in range(len(old) + 1))
    refuse_empty_links(texts)
    for element, text in texts.items():
        element.text = text
        element.set(SPACE, "preserve")  # otherwise Word drops spaces at either end


def refuse_empty_links(texts: dict[etree._Element, str]) -> None:
    links = {link for element in texts for link in element.iterancestors(LINK)}
    for link in links:
        if not any(texts.get(t, t.text) for t in link.iter(TEXT)):
            raise CannotEdit("This would remove all the text of a link.")


def apply_font(p, fix: FontFix) -> None:
    """Set the font and size on the runs of the fix. The East Asian font is not checked, so it stays."""
    runs = visible_runs(p)
    for number in fix.runs:
        properties = runs[number].get_or_add_rPr()
        fonts = properties.get_or_add_rFonts()
        for name in FONT_NAMES:
            fonts.set(name, fix.font)
        for name in THEME_FONTS:  # Word would use these instead of the names
            fonts.attrib.pop(name, None)
        properties.sz_val = Pt(fix.size)
        size = properties.find(qn("w:sz"))
        size_cs = properties.find(SIZE_CS)
        if size_cs is None:
            size_cs = properties.makeelement(SIZE_CS)
            size.addnext(size_cs)  # Word needs it exactly there
        size_cs.set(qn("w:val"), size.get(qn("w:val")))


def remove_font(properties) -> None:
    fonts = properties.find(qn("w:rFonts"))
    if fonts is not None:
        for name in (*FONT_NAMES, *THEME_FONTS):
            fonts.attrib.pop(name, None)
        if not fonts.attrib:
            properties.remove(fonts)
    for size in properties.findall(qn("w:sz")) + properties.findall(SIZE_CS):
        properties.remove(size)
    if len(properties) == 0:
        properties.getparent().remove(properties)


def skeleton(p, any_font_in: Collection[int] = ()) -> bytes:
    """The paragraph's XML without its text: runs, formatting, links and tracked changes.
    The font name and size are left out for the runs with these numbers."""
    bare = copy.deepcopy(p)
    if any_font_in:
        for number, r in enumerate(visible_runs(bare)):
            if number in any_font_in and r.rPr is not None:
                remove_font(r.rPr)
    for element in bare.iter(TEXT):
        element.text = ""
        element.attrib.pop(SPACE, None)
    return etree.tostring(bare, with_tail=False)


def corrected_docx(original: bytes, edits: Sequence[TextEdit], fonts: Sequence[FontFix] = ()) -> bytes:
    """A copy of the file with the changes made. Only the main document part is rewritten."""
    if not edits and not fonts:
        return original
    by_paragraph = defaultdict(list)
    for edit in edits:
        by_paragraph[edit.paragraph_index].append(edit)

    with open_word(original) as document:
        paragraphs = [paragraph._p for paragraph in document.paragraphs]
        depths = open_fields(paragraphs)
        for index, paragraph_edits in by_paragraph.items():
            apply_edits(paragraphs[index], paragraph_edits, depths[index])
        for fix in fonts:  # an edit never adds or removes a run, so the numbers are still right
            apply_font(paragraphs[fix.paragraph_index], fix)
        document_xml = document.part.blob

    out = io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(original)) as source, zipfile.ZipFile(out, "w") as target:
        for entry in source.infolist():
            data = document_xml if entry.filename == DOCUMENT_XML else source.read(entry)
            target.writestr(copy.copy(entry), data)  # writing changes the entry object, so use a copy
    return out.getvalue()
