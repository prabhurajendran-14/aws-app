"""Small helpers for showing findings to people."""
from __future__ import annotations

import html

from docqa.guardrails import normalise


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
