"""Body text must use the house font and size."""
from __future__ import annotations

import re
from collections.abc import Callable

from docqa.models import Document, Finding, HouseStyle, Paragraph, Run

SKILL = "font_and_size"

# In these fonts every character is a picture, such as a tick. Another font would show a letter.
SYMBOL_FONTS = {"Symbol", "Wingdings", "Wingdings 2", "Wingdings 3", "Webdings"}

# Words that CSS allows in place of a font name. Text pasted from a web page can bring them along.
CSS_WORDS = {"inherit", "initial", "unset", "revert", "revert-layer",
             "serif", "sans-serif", "monospace", "cursive", "fantasy", "system-ui"}

Advice = Callable[[Paragraph, Run, HouseStyle], str]


def fixed_advice(paragraph: Paragraph, run: Run, style: HouseStyle) -> str:
    """For checks without choices. The saved evaluation results contain this sentence."""
    return "Clear the direct formatting so the text follows the Normal style."


def is_wrong(font_name: str | None, font_size: float | None, style: HouseStyle) -> bool:
    if font_name in SYMBOL_FONTS:
        return False
    return ((font_name is not None and font_name != style.body_font)
            or (font_size is not None and font_size != style.body_size))


def advice_for_the_cause(paragraph: Paragraph, run: Run, style: HouseStyle) -> str:
    """Whether to clear formatting done by hand, change a style, or both."""
    change = f"to {style.body_font} {style.body_size:g} pt."
    advice = []
    if is_wrong(run.direct_font_name, run.direct_font_size, style):
        advice.append("Clear the direct formatting on this text.")
    if is_wrong(run.character_style_font_name, run.character_style_font_size, style):
        advice.append(f"Change the {run.character_style} style {change}")
    if is_wrong(paragraph.style_font_name, paragraph.style_font_size, style):
        advice.append(f"Change the {paragraph.style} style {change}")
    return " ".join(advice)


def describe(run: Run, style: HouseStyle) -> str:
    if run.font_name is not None and run.font_name.strip().lower() in CSS_WORDS:
        return "This text has no real font name, probably because it was pasted from a web page."
    found = f"{run.font_name or 'unknown font'} {run.font_size or '?'} pt"
    return f"Body text is in {found}; house style is {style.body_font} {style.body_size:g} pt."


def short_sizes(issue: str) -> str:
    """Whole sizes without decimals: 11 pt, not 11.0 pt."""
    return re.sub(r"(\d)\.0 pt", r"\1 pt", issue)


def check(doc: Document, style: HouseStyle, advise: Advice = fixed_advice) -> list[Finding]:
    findings = []
    for paragraph in doc.paragraphs:
        if not paragraph.is_body:
            continue
        for run in paragraph.runs:
            if not run.text.strip():
                continue
            if not is_wrong(run.font_name, run.font_size, style):
                continue
            findings.append(Finding(
                skill=SKILL,
                paragraph_index=paragraph.index,
                quote=run.text.strip(),
                issue=describe(run, style),
                suggested_fix=advise(paragraph, run, style),
                severity="low",
                confidence=1.0,
            ))
            break  # one finding per paragraph is enough
    return findings


def check_chosen_font(doc: Document, style: HouseStyle) -> list[Finding]:
    """The same findings, in words for the user: advice that fits the cause and names the chosen
    font, and short sizes. The saved evaluation results have the wording of check()."""
    return [finding.model_copy(update={"issue": short_sizes(finding.issue)})
            for finding in check(doc, style, advice_for_the_cause)]
