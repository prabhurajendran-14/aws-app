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
