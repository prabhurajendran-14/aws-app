"""Small helpers for showing findings to people."""
from __future__ import annotations

import html

from docqa.guardrails import normalise
from docqa.review.checklist import CHECKS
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


# Why an AI check did not run, for the user. The first words found in the saved reason count.
PLAIN_REASONS = [
    ("LLM not configured", "the AI service is not connected"),
    ("unavailable", "the AI service did not answer"),
    ("AuthenticationError", "the AI service did not accept the API key"),
    ("PermissionDeniedError", "the AI service did not accept the API key"),
    ("reached the cap", "this document needs more AI requests than the limit allows"),
    ("without calling a tool", "the AI's answer could not be used"),
    ("not in the right form", "the AI's answer could not be used"),
    ("no report after", "the AI's answer could not be used"),
]


def ai_checks_not_run(failed_skills: dict[str, str]) -> list[str]:
    """One sentence for each reason, with all the checks that it stopped."""
    stopped: dict[str, list[str]] = {}
    for skill, saved in failed_skills.items():
        reason = next((plain for words, plain in PLAIN_REASONS if words in saved), "of an unexpected error")
        stopped.setdefault(reason, []).append(CHECKS[skill].lower())
    sentences = []
    for reason, names in stopped.items():
        together = " and ".join(filter(None, [", ".join(names[:-1]), names[-1]]))
        sentences.append(f"{together[0].upper()}{together[1:]} were not checked, because {reason}.")
    return sentences


def not_checked(status: str, table_count: int | None, unreadable_font_count: int,
                has_choices: bool, failed_skills: dict[str, str], form_field_count: int = 0,
                has_table_of_contents: bool = False) -> list[str]:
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
    if has_table_of_contents:
        lines.append("The table of contents was not checked.")
    if form_field_count:
        fields = "1 form field was" if form_field_count == 1 else f"{form_field_count} form fields were"
        lines.append(f"{fields} not checked.")
    if unreadable_font_count:
        plural = "" if unreadable_font_count == 1 else "s"
        lines.append(f"The font of {unreadable_font_count} paragraph{plural} could not be read.")
    if not has_choices:
        lines.append("Non-breaking spaces and spacing were not checked, because no document type was chosen.")
    return lines + ai_checks_not_run(failed_skills)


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
