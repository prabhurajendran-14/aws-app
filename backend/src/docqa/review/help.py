"""What the Help page says about the checks and the known limits.

Only the text that must agree with something else is here: the checks with the checklist, and the
limits with docs/known-limits.md. Tests compare both. The rest of the Help page is in the frontend.
"""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel

from docqa.config import Limits
from docqa.review.checklist import CHECKS
from docqa.skills.llm import LLM_SKILLS, cross_references, defined_terms, party_names
from docqa.skills.rules import (
    font_and_size,
    heading_styles,
    leftover_markup,
    non_breaking_spaces,
    numbering_gaps,
    placeholders,
    spacing,
)


class HelpEntry(BaseModel):
    finds: str
    example: str  # made up
    example_fixed: str | None = None  # the example after the fix, when its words can show it
    # fix: the app corrects it. type: a person types the right words in the app. word: in Word only.
    in_app: Literal["fix", "type", "word"]


class CheckHelp(HelpEntry):
    skill: str
    name: str
    by_ai: bool


class KnownLimit(BaseModel):
    title: str
    text: str


class Help(BaseModel):
    checks: list[CheckHelp]  # in the order of the checklist
    known_limits: list[KnownLimit]
    max_file_mb: float
    max_paragraphs: int


CHECK_HELP = {
    non_breaking_spaces.SKILL: HelpEntry(
        finds="Words that belong on one line, such as a number and its unit, \"Section\" and its number, or a "
              "day and its month, with an ordinary space between them.",
        example="Pay within 30 days.", example_fixed="Pay within 30\u00a0days.", in_app="fix"),
    spacing.SKILL: HelpEntry(
        finds="The wrong number of spaces. US documents have two after a full stop, colon or question mark. "
              "Other documents have one. The example is for a US document.",
        example="Fees are due. Interest is added.", example_fixed="Fees are due.  Interest is added.",
        in_app="fix"),
    placeholders.SKILL: HelpEntry(
        finds="Text that still has to be filled in: [INSERT ...], [ ], [\u25cf], TBC, TBA, TBD or XX.",
        example="Fees start on [INSERT DATE].", in_app="word"),
    font_and_size.SKILL: HelpEntry(
        finds="Body text that is not in the font and size you chose.",
        example="A paragraph in Calibri 11 when you chose Arial 10.", in_app="fix"),
    heading_styles.SKILL: HelpEntry(
        finds="A short bold line that looks like a heading but has no Heading style, so Word leaves it out of "
              "the table of contents.",
        example="\"Fees and Payment\" as ordinary bold text.", in_app="word"),
    numbering_gaps.SKILL: HelpEntry(
        finds="Numbers of main headings that skip, repeat or go back.",
        example="1. Fees, 2. Term, 4. Notices.", in_app="word"),
    leftover_markup.SKILL: HelpEntry(
        finds="Tracked changes, comments and highlighting left in the text. Tracked changes are text that was "
              "inserted, deleted, moved or reformatted.",
        example="A comment that says \"check this date\".", in_app="word"),
    defined_terms.SKILL: HelpEntry(
        finds="A defined term with other capitals, or another word for the same party or thing.",
        example="\"The Supplier\" is defined, and later it says \"the Vendor\".", in_app="type"),
    cross_references.SKILL: HelpEntry(
        finds="A reference to a clause that does not exist, or that is about something else.",
        example="\"See clause 9\" when the last clause is 7.", in_app="type"),
    party_names.SKILL: HelpEntry(
        finds="A party's full name written in another way.",
        example="\"Example Holdings Limited\", and later \"Example Holdings Ltd\".", in_app="type"),
}

# The same titles and texts, in the same order, as the first part of docs/known-limits.md.
KNOWN_LIMITS = [
    KnownLimit(
        title="Some parts of a document are not read",
        text="Tables, headers, footers and footnotes are not checked. An automatic table of contents and "
             "the text in some Word form fields, called content controls, are not read either. The page "
             'shows "Part of the document: not shown" in their place, and "Not checked" names the table '
             "of contents and says how many form fields there are.",
    ),
    KnownLimit(
        title="Headings get fewer checks",
        text="Font and spacing are not checked in headings.",
    ),
    KnownLimit(
        title="Only main clause numbers are checked",
        text="The app checks 1, 2, 3 at the start of main headings. It does not check numbers such as 1.1,"
             " or numbers that Word adds automatically, so a correct cross-reference to an automatic "
             "number may be reported as wrong.",
    ),
    KnownLimit(
        title="Some checks are not built yet",
        text="The app does not check curly or straight quotes, justification, page breaks, headings left "
             "alone at the end of a page, page numbers, margins, section breaks, the table of contents or "
             "the order of definitions.",
    ),
    KnownLimit(
        title="Spacing follows fixed rules",
        text="The spacing checks follow a list of rules and do not understand the sentence. They can miss "
             'a space, or suggest a wrong one after an abbreviation they do not know, such as "Capt.".',
    ),
    KnownLimit(
        title="Extra non-breaking spaces stay",
        text="The app adds non-breaking spaces but does not remove ones that are already there, such as "
             "those pasted from a web page.",
    ),
    KnownLimit(
        title="One font for all body text",
        text="All body text is checked against the one font you choose. Text in a symbol font is left "
             "alone, and the font of Arabic, Chinese and similar text is not checked.",
    ),
    KnownLimit(
        title="A font fix does not change the styles",
        text="The fix is made on the text itself. New text typed in Word later can still get the old font,"
             " and automatic list numbers and bullets keep theirs.",
    ),
    KnownLimit(
        title="Some text must be corrected in Word",
        text="The app cannot change automatic cross-references, text boxes, content controls or moved "
             "text, or the font of a paragraph with tracked changes. These stay amber, with the reason.",
    ),
    KnownLimit(
        title="Only part of the text can be typed over",
        text="You can type new words for defined terms, cross-references and party names, and only for the"
             " highlighted words. Correct everything else in Word.",
    ),
    KnownLimit(
        title="Tracked changes are only reported",
        text="Text that was inserted, deleted, moved or reformatted with tracked changes is reported, but "
             "you accept or reject the changes in Word. Tracked changes in tables and to the page setup "
             "are not reported.",
    ),
    KnownLimit(
        title="The AI can be wrong",
        text="The three AI checks can miss a problem or report one that is not there. They do not run "
             "again on the corrected copy, so nobody checks the meaning of text you type.",
    ),
    KnownLimit(
        title="Long documents",
        text="A document can have 2,000 paragraphs, but the three AI checks run only up to 420. For a "
             "longer one the page says that it is too long for the AI checks. Long documents with many "
             "fixes also take several seconds at each step. When the app runs online, it refuses a "
             "document with so much text that the result cannot be saved, and asks you to split it.",
    ),
    KnownLimit(
        title="The page is not the exact layout",
        text="The page shows the text, not the layout. It leaves out table contents, automatic numbers and"
             " the document's own underlines, uses another font if yours is not on this computer, and "
             "shows very pale text in the normal colour.",
    ),
    KnownLimit(
        title="The Word file does not show what changed",
        text="The corrected file does not mark the app's changes as tracked changes. The change report "
             "lists them instead. A digital signature in your original is not valid in the new copy.",
    ),
    KnownLimit(
        title="There is no sign-in",
        text="There is one shared access code and no accounts. A name is whatever someone types, and anyone "
             "with the code and the link can open the document. Only the guided tour needs no code, and it "
             "opens nothing but its own sample document.",
    ),
    KnownLimit(
        title="Documents are kept for a day",
        text="After 24 hours nobody can open a document here, and it is deleted with its name, the quotes and "
             "your typed text. Delete document on the Review or the Preview page does this at once. Text for "
             "the AI checks goes to the AI provider, which may keep it for a limited time.",
    ),
    KnownLimit(
        title="A check can be lost",
        text="If the server stops during a check, the page says so after at most 10 minutes. "
             "Press Check again. You do not have to upload the document again.",
    ),
    KnownLimit(
        title="Online, only some documents a day",
        text="When the app runs online, at most 2 documents are checked at once and 50 a day, for "
             "everyone together. The page says when you can try again, and a refused upload is not "
             "saved. Check again counts too. The tour does not.",
    ),
    KnownLimit(
        title="The tour without the access code has limits",
        text="Without the access code, 10 tours can be started in an hour from one network, and 200 in a "
             "day by everyone together. A tour ends after 2 hours, or when a new version of the app starts. "
             "One tour can have 200 decisions and typed wording of 500 characters. With the code there are "
             "none of these limits.",
    ),
    KnownLimit(
        title="The sample's AI results are saved ones",
        text="The tour's sample document shows AI results from an earlier check. The rest of it is checked"
             " for real, and your own documents always get a new check.",
    ),
]


def help_page(limits: Limits) -> Help:
    """A check without an entry gives a KeyError, so it cannot be left out by mistake."""
    return Help(
        checks=[CheckHelp(skill=skill, name=name, by_ai=skill in LLM_SKILLS, **CHECK_HELP[skill].model_dump())
                for skill, name in CHECKS.items()],
        known_limits=KNOWN_LIMITS, max_file_mb=limits.max_file_mb, max_paragraphs=limits.max_paragraphs)
