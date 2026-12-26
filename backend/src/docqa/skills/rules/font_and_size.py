"""Body text must use the house font and size."""
from __future__ import annotations

from docqa.models import Document, Finding, HouseStyle

SKILL = "font_and_size"


def check(doc: Document, style: HouseStyle) -> list[Finding]:
    findings = []
    for paragraph in doc.paragraphs:
        if not paragraph.is_body:
            continue
        for run in paragraph.runs:
            if not run.text.strip():
                continue
            wrong_font = run.font_name is not None and run.font_name != style.body_font
            wrong_size = run.font_size is not None and run.font_size != style.body_size
            if not (wrong_font or wrong_size):
                continue
            found = f"{run.font_name or 'unknown font'} {run.font_size or '?'} pt"
            findings.append(Finding(
                skill=SKILL,
                paragraph_index=paragraph.index,
                quote=run.text.strip(),
                issue=f"Body text is in {found}; house style is {style.body_font} {style.body_size:g} pt.",
                suggested_fix="Clear the direct formatting so the text follows the Normal style.",
                severity="low",
                confidence=1.0,
            ))
            break  # one finding per paragraph is enough
    return findings
