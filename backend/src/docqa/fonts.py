"""Work out the font and size of a run in the order Word uses.

Formatting by hand comes first, then the character style, then the paragraph style, then the
document defaults. A style falls back to the style it is based on. At each of these levels the
font may be a name or a link to the theme, for example "the theme's body font".
"""
from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass

from docx.document import Document as DocxDocument
from docx.enum.style import WD_STYLE_TYPE
from docx.opc.constants import RELATIONSHIP_TYPE
from docx.oxml import parse_xml
from docx.oxml.ns import qn
from lxml import etree

DRAWING = "{http://schemas.openxmlformats.org/drawingml/2006/main}"
# The end of a theme link, such as minorHAnsi, says which of the theme's fonts it means.
THEME_SCRIPTS = {"HAnsi": "latin", "Ascii": "latin", "EastAsia": "ea", "Bidi": "cs"}

UNREADABLE = ""  # a level sets a font, but its name cannot be found


@dataclass(frozen=True)
class Font:
    """What one level sets. None means that it leaves the value to the next level."""

    name: str | None = None
    size: float | None = None  # in points

    def over(self, lower: Font) -> Font:
        return Font(self.name if self.name is not None else lower.name,
                    self.size if self.size is not None else lower.size)


def theme_of(docx: DocxDocument):
    """The theme's XML, or None without a usable theme."""
    try:
        return parse_xml(docx.part.part_related_by(RELATIONSHIP_TYPE.THEME).blob)
    except (KeyError, etree.XMLSyntaxError):  # no theme, or a damaged one
        return None


def read_theme(docx: DocxDocument) -> dict[str, str]:
    """The theme's fonts by link name, such as {"minorHAnsi": "Aptos"}. Empty without a usable theme."""
    theme = theme_of(docx)
    if theme is None:
        return {}
    fonts = {}
    for kind in ("major", "minor"):
        for script, tag in THEME_SCRIPTS.items():
            font = theme.find(f".//{DRAWING}{kind}Font/{DRAWING}{tag}")
            if font is not None and font.get("typeface"):
                fonts[f"{kind}{script}"] = font.get("typeface")
    return fonts


class FontReader:
    """Reads the fonts of one document. Each style is worked out once and remembered."""

    def __init__(self, docx: DocxDocument) -> None:
        self.theme = read_theme(docx)
        styles = docx.styles
        self.styles = {style.styleId: style for style in reversed(styles.element.style_lst)}
        default = styles.default(WD_STYLE_TYPE.PARAGRAPH)
        self.default_style_id = default.style_id if default is not None else None
        path = "/".join(qn(f"w:{tag}") for tag in ("docDefaults", "rPrDefault", "rPr"))
        self.defaults = self.read(styles.element.find(path))
        self.style_fonts: dict[str | None, Font] = {}

    def read(self, properties) -> Font:
        """The font that one <w:rPr> element sets."""
        if properties is None:
            return Font()
        name = None
        fonts = properties.find(qn("w:rFonts"))
        if fonts is not None:
            link = fonts.get(qn("w:asciiTheme"))
            # When both are there, Word uses the theme font and ignores the name.
            name = self.theme.get(link, UNREADABLE) if link else fonts.get(qn("w:ascii"))
        size = properties.sz_val
        return Font(name, size.pt if size is not None else None)

    def chain(self, style_id: str | None) -> Iterator:
        """A style, the style it is based on, and so on. Styles based on each other are read once."""
        seen = set()
        while style_id in self.styles and style_id not in seen:
            seen.add(style_id)
            yield self.styles[style_id]
            style_id = self.styles[style_id].basedOn_val

    def of_style(self, style_id: str | None) -> Font:
        if style_id not in self.style_fonts:
            font = Font()
            for style in self.chain(style_id):
                font = font.over(self.read(style.rPr))
            self.style_fonts[style_id] = font
        return self.style_fonts[style_id]

    def of_paragraph(self, p_element) -> Font:
        """What the paragraph's style and the document defaults give."""
        style_id = p_element.style if p_element.style in self.styles else self.default_style_id
        return self.of_style(style_id).over(self.defaults)

    def of_run(self, r_element, p_element) -> Font:
        """What Word shows for a run of this paragraph."""
        direct, character = self.read(r_element.rPr), self.of_style(r_element.style)
        return direct.over(character).over(self.of_paragraph(p_element))

    def character_style_name(self, r_element) -> str | None:
        style = self.styles.get(r_element.style)
        return (style.name_val or style.styleId) if style is not None else None
