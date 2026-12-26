"""Small helpers for showing findings to people."""
from __future__ import annotations

import html

from docqa.guardrails import normalise
from docqa.skills.rules import font_and_size


def highlight(context: str | None, quote: str) -> str:
    """Return HTML for the paragraph with the quote wrapped in <mark>.

    Everything is escaped first, so document text can never inject HTML into the page.
    """
    if not context:
        return f"<mark>{html.escape(quote)}</mark>"
    start = context.find(quote)
    if start == -1:  # quote marks or spacing differ: fall back to a looser match
        loose_context, loose_quote = normalise(context), normalise(quote)
        start = loose_context.find(loose_quote)
        if start == -1:
            return html.escape(context)
        context, quote = loose_context, loose_quote
    end = start + len(quote)
    return (html.escape(context[:start]) + "<mark>" + html.escape(context[start:end]) + "</mark>"
            + html.escape(context[end:]))


def not_checked(status: str, table_count: int | None, unreadable_font_count: int,
                has_choices: bool, failed_skills: dict[str, str]) -> list[str]:
    """What a reader must not take as checked, one sentence each.

    Worked out from the run log when a report is read, so runs saved earlier have it too.
    """
    if status == "rejected_input":
        return ["Nothing was checked, because the file was refused."]
    if not table_count:
        tables = "Tables are not checked."
    elif table_count == 1:
        tables = "1 table was not checked."
    else:
        tables = f"{table_count} tables were not checked."
    lines = [
        tables,
        "Headers, footers and footnotes are not checked.",
        "Headings are not checked for font or spacing.",
    ]
    if unreadable_font_count:
        plural = "" if unreadable_font_count == 1 else "s"
        lines.append(f"The font of {unreadable_font_count} paragraph{plural} could not be read.")
    if not has_choices:
        lines.append("Non-breaking spaces and spacing were not checked, because no document type was chosen.")
    for skill, reason in failed_skills.items():
        reason = " ".join(reason.removeprefix(f"{skill}: ").split())  # on one line, name not repeated
        lines.append(f"The AI check for {skill.replace('_', ' ')} did not run: {reason}")
    return lines


def group_font_findings(findings: list[dict]) -> list[dict]:
    """One line per wrong font and size, with a count and the separate findings underneath.

    The issue text names the font and size, so findings with the same text belong together.
    """
    groups: dict[str, list[dict]] = {}
    for finding in findings:
        if finding["skill"] == font_and_size.SKILL:
            groups.setdefault(finding["issue"], []).append(finding)
    return [
        {
            # The font rule reports each paragraph at most once, so this counts paragraphs.
            "summary": f"{len(found)} paragraph{'' if len(found) == 1 else 's'}: {issue}",
            "count": len(found),
            "findings": found,
        }
        for issue, found in groups.items()
    ]
