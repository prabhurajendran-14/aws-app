"""The colour, bold and italic of a run, in the order Word uses. Only for drawing the document.

The checks never see this: they read fonts with docqa.fonts, which this module leaves as it is.
"""
from __future__ import annotations

import colorsys
import re
from typing import NamedTuple

from docx.document import Document as DocxDocument
from docx.oxml.ns import qn

from docqa.fonts import DRAWING, FontReader, theme_of

HEX = re.compile(r"[0-9A-Fa-f]{6}")
AUTOMATIC = "auto"  # a level asks for the normal text colour, so the levels below do not count
# What the names in a document mean in the theme, unless its settings say otherwise.
THEME_NAMES = {"dark1": "dk1", "light1": "lt1", "dark2": "dk2", "light2": "lt2",
               "hyperlink": "hlink", "followedHyperlink": "folHlink",
               **{f"accent{number}": f"accent{number}" for number in range(1, 7)}}
MAPPED = {"text1": ("t1", "dark1"), "text2": ("t2", "dark2"),
          "background1": ("bg1", "light1"), "background2": ("bg2", "light2")}


class Look(NamedTuple):
    """What one level sets. None means that it leaves the value to the next level."""

    colour: str | None = None
    bold: bool | None = None
    italic: bool | None = None

    def over(self, lower: Look) -> Look:
        return Look(*(mine if mine is not None else other for mine, other in zip(self, lower, strict=True)))


def is_on(properties, tag: str) -> bool | None:
    element = properties.find(qn(tag))
    if element is None:
        return None
    return element.get(qn("w:val"), "1") in ("1", "true", "on")


def switched(document: bool | None, paragraph: bool | None, character: bool | None) -> bool:
    """Bold and italic in two styles switch each other off, except when the document defaults set them."""
    return bool(document) or bool(paragraph) != bool(character)


def tinted(colour: str, shade: str | None, tint: str | None) -> str | None:
    """A theme colour made darker or lighter. Only its lightness changes."""
    try:
        darker, lighter = (int(value, 16) / 255 if value else 1 for value in (shade, tint))
    except ValueError:
        return None
    red, green, blue = (int(colour[i:i + 2], 16) / 255 for i in (0, 2, 4))
    hue, light, strength = colorsys.rgb_to_hls(red, green, blue)
    light = min(max(light * darker * lighter + 1 - lighter, 0), 1)
    return "".join(f"{round(part * 255):02X}" for part in colorsys.hls_to_rgb(hue, light, strength))


class LookReader:
    """Reads the looks of one document. Each style is worked out once and remembered."""

    def __init__(self, docx: DocxDocument, fonts: FontReader) -> None:
        self.fonts = fonts
        self.theme = self.read_theme(docx)
        path = "/".join(qn(f"w:{tag}") for tag in ("docDefaults", "rPrDefault", "rPr"))
        self.defaults = self.read(docx.styles.element.find(path))
        self.styles: dict[str | None, Look] = {}

    @staticmethod
    def read_theme(docx: DocxDocument) -> dict[str, str]:
        """The theme's colours by the names that a document uses, such as {"accent1": "4472C4"}."""
        theme = theme_of(docx)
        scheme = theme.find(f".//{DRAWING}clrScheme") if theme is not None else None
        if scheme is None:
            return {}
        found = {}
        for name, tag in THEME_NAMES.items():
            entry = scheme.find(f"{DRAWING}{tag}")
            value = next((part.get("lastClr") or part.get("val") for part in entry), "") if entry is not None else ""
            if HEX.fullmatch(value or ""):
                found[name] = value.upper()
        mapping = docx.settings.element.find(qn("w:clrSchemeMapping"))
        for name, (key, usual) in MAPPED.items():
            meant = mapping.get(qn(f"w:{key}"), usual) if mapping is not None else usual
            if meant in found:
                found[name] = found[meant]
        return found

    def colour(self, properties) -> str | None:
        element = properties.find(qn("w:color"))
        if element is None:
            return None
        if name := element.get(qn("w:themeColor")):  # Word uses it and ignores the value beside it
            base = self.theme.get(name)
            made = tinted(base, element.get(qn("w:themeShade")), element.get(qn("w:themeTint"))) if base else None
            return made or AUTOMATIC
        value = element.get(qn("w:val"), "")
        return value.upper() if HEX.fullmatch(value) else AUTOMATIC

    def read(self, properties) -> Look:
        """What one <w:rPr> element sets."""
        if properties is None:
            return Look()
        return Look(self.colour(properties), is_on(properties, "w:b"), is_on(properties, "w:i"))

    def of_style(self, style_id: str | None) -> Look:
        if style_id not in self.styles:
            look = Look()
            for style in self.fonts.chain(style_id):
                look = look.over(self.read(style.rPr))
            self.styles[style_id] = look
        return self.styles[style_id]

    def of_run(self, r, p) -> Look:
        """What Word shows for a run of this paragraph. No colour: the normal colour, or not known."""
        direct, character = self.read(r.rPr), self.of_style(r.style)
        paragraph = self.of_style(p.style if p.style in self.fonts.styles else self.fonts.default_style_id)
        colour = direct.over(character).over(paragraph).over(self.defaults).colour
        return Look(
            colour=None if colour == AUTOMATIC else colour,
            bold=direct.bold if direct.bold is not None
            else switched(self.defaults.bold, paragraph.bold, character.bold),
            italic=direct.italic if direct.italic is not None
            else switched(self.defaults.italic, paragraph.italic, character.italic))
