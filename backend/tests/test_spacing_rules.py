"""Checks on spaces. In the examples ° is a non-breaking space and · an ordinary one."""
import time

import pytest

from docqa.skills.rules import non_breaking_spaces


def real(text: str) -> str:
    return text.replace("°", "\u00a0").replace("·", " ")


def apply(text: str, edits) -> str:
    for edit in sorted(edits, key=lambda e: e.start, reverse=True):
        text = text[:edit.start] + edit.replacement + text[edit.end:]
    return text


# non_breaking_spaces -------------------------------------------------------

NBSP_CHANGES = [
    # references
    ("See Section 4 below.", "See Section°4 below."),
    ("Section··4", "Section°4"),
    ("Section 4.2(a)", "Section°4.2(a)"),
    ("Schedule A", "Schedule°A"),
    ("SECTION 4", "SECTION°4"),
    ("Schedule B", "Schedule°B"),
    ("Article IV", "Article°IV"),
    ("the Series A Preferred", "the Series°A Preferred"),
    ("Sections 4 and 5", "Sections°4 and 5"),
    ("Appendices 1 to 3", "Appendices°1 to 3"),
    ("under Section 4(a) the Supplier", "under Section°4(a) the Supplier"),
    ("under paragraph (a) the Supplier", "under paragraph°(a)°the Supplier"),
    ("under paragraphs (a) and (b) the Supplier", "under paragraphs°(a) and (b) the Supplier"),
    ("paragraphs (a) to (c) apply", "paragraphs°(a) to (c) apply"),
    # dates
    ("on January 5, 2026", "on January°5, 2026"),
    ("January 5th", "January°5th"),
    ("on 5 January 2026", "on 5°January 2026"),
    ("5 January 2027", "5°January 2027"),
    ("5th January", "5th°January"),
    ("In March 12 people attended", "In March°12 people attended"),  # the owner wants this one
    ("31 May", "31°May"),
    ("On 5 March 10 people attended", "On 5°March 10 people attended"),
    ("In May 30 days passed", "In May 30°days passed"),
    # names
    ("Dr. Smith and Mrs. de Souza", "Dr.°Smith and Mrs.°de Souza"),
    ("Dr.··Smith", "Dr.°Smith"),
    ("Dr.°·Smith", "Dr.°Smith"),
    ("Mr Smith", "Mr°Smith"),
    ("Mrs Jones", "Mrs°Jones"),
    ("Ms Lee", "Ms°Lee"),
    ("Dr Élan", "Dr°Élan"),
    # list numbers
    ("shall (a) deliver under Section 4 and (b) invoice", "shall (a)°deliver under Section°4 and (b)°invoice"),
    ("shall: (1) deliver; and (2) invoice", "shall: (1)°deliver; and (2)°invoice"),
    ("(a) the Supplier", "(a)°the Supplier"),
    ("(a) to deliver and (b) to invoice", "(a)°to deliver and (b)°to invoice"),
    ("(iv) the Supplier", "(iv)°the Supplier"),
    ("(a) hire fifty (50), and (b) pay", "(a)°hire fifty (50), and (b)°pay"),
    ("(a)(i) the Supplier", "(a)(i)°the Supplier"),
    # a single label keeps the space after it, whatever word comes before; the owner wants this
    ("condition (a) is met", "condition (a)°is met"),
    ("item (b) applies", "item (b)°applies"),
    ("paragraph (c) sets out", "paragraph°(c)°sets out"),
    ("clause (iv) applies", "clause°(iv)°applies"),
    ("this paragraph (a) applies", "this paragraph°(a)°applies"),
    ("paragraph (a)(i) applies", "paragraph°(a)(i)°applies"),
    ("paragraphs (a) or (b) apply", "paragraphs°(a) or (b) apply"),
    ("paragraphs (a), (b) and (c) apply", "paragraphs°(a), (b) and (c) apply"),
    # numbers and units
    ("within 30 days", "within 30°days"),
    ("30 Days", "30°Days"),
    ("1 day", "1°day"),
    ("a 12 month term", "a 12°month term"),
    ("2 weeks", "2°weeks"),
    ("24 hours", "24°hours"),
    ("3 years", "3°years"),
    ("1,000 hours", "1,000°hours"),
    ("1,000 days", "1,000°days"),
    ("$2.5 million", "$2.5°million"),
    ("within thirty (30) days", "within thirty (30)°days"),
    ("five (5) years", "five (5)°years"),
    ("$25 billion", "$25°billion"),
    ("2.5 million", "2.5°million"),
    ("twenty (20) million", "twenty (20)°million"),
    ("the Supplier may 5 times a year", "the Supplier may 5°times a year"),
    ("within 30 business days", "within 30°business days"),
    ("within 30 working days", "within 30°working days"),
    ("within 30 calendar days", "within 30°calendar days"),
    ("30 Business Days", "30°Business Days"),
    ("1 business day", "1°business day"),
    ("thirty (30) business days", "thirty (30)°business days"),
    # a reference or a quantity
    ("send Schedule 30 business days before", "send Schedule 30°business days before"),
    ("send the schedule 30 working days before", "send the schedule 30°working days before"),
    ("In March 30 calendar days passed", "In March 30°calendar days passed"),
    ("send the schedule 30 days before", "send the schedule 30°days before"),
    ("send Schedule 30 days before", "send Schedule 30°days before"),
    ("send Schedule 1 day before", "send Schedule 1°day before"),
    ("send Schedule 2 weeks before", "send Schedule 2°weeks before"),
    ("send Schedule 6 months before", "send Schedule 6°months before"),
    ("send Schedule 3 years before", "send Schedule 3°years before"),
    ("send Schedule 24 hours before", "send Schedule 24°hours before"),
    ("send Schedule 5 times a year", "send Schedule 5°times a year"),
    ("publish rules 30 days before", "publish rules 30°days before"),
    ("clause 5 time is of the essence", "clause°5 time is of the essence"),
    ("Section 4.2 time is of the essence", "Section°4.2 time is of the essence"),
    ("clauses 4 and 5 time is", "clauses°4 and 5 time is"),
    ("under Section 4 and 30 days after", "under Section°4 and 30°days after"),
]


@pytest.mark.parametrize("before, after", NBSP_CHANGES)
def test_non_breaking_space_is_suggested(before, after):
    text = real(before)
    assert apply(text, non_breaking_spaces.suggest(text)) == real(after)


NBSP_LEFT_ALONE = [
    "This section explains",
    "a series of meetings",
    'this section (the "Fees")',
    "this Section I will",
    "In this paragraph I confirm",
    "the schedule (as amended)",
    "the intersection 4",
    "Under this section 5% interest is due",
    "Section°4",
    "30°days",
    "5°January",
    "Mr°Smith",
    "January 2026",
    "2026 January",
    "32 January",
    "January 45",
    "January 5.30",
    "the Supplier may",
    "5 Times Square",
    "10 minutes",
    "the Mr and Mrs titles",
    "a Dr will attend",
    "two (2) copies",
    "conditions (a) and (b) are met",
    "conditions (a) or (b) are met",
    "conditions (a) to (c) are met",
    "(a) or (b)",
    "(a), (b) and (c) are met",
    "items (1) and (2) are met",
    "send the schedule 10 minutes before",
    "the Supplier(s) shall",
    "thirty days",
    "30-day",
    "30-day period",
    "30°business days",
    "30 business meetings",
    "thirty business days",
    "the 5th day",
    "Section\t4",
    "(a)\tthe Supplier",
    "Dr.\nSmith",
    "(c) 2026 Acme",
    "Section·",
    "",
]


@pytest.mark.parametrize("text", NBSP_LEFT_ALONE)
def test_no_non_breaking_space_is_suggested(text):
    assert non_breaking_spaces.suggest(real(text)) == []


@pytest.mark.parametrize("before, after", NBSP_CHANGES)
def test_corrected_text_has_nothing_left_to_fix(before, after):
    assert non_breaking_spaces.suggest(real(after)) == []


@pytest.mark.parametrize("text", [" " * 100_000, "the fee " * 25_000], ids=["one gap", "many gaps"])
def test_very_long_paragraph_is_fast(text):
    start = time.perf_counter()
    assert non_breaking_spaces.suggest(text) == []
    assert time.perf_counter() - start < 2


def test_finding_quotes_the_document(new_doc, parse):
    new_doc.add_paragraph("As set out in Section  4 below.")
    doc = parse(new_doc)
    [finding] = non_breaking_spaces.check(doc)
    assert (finding.skill, finding.paragraph_index) == ("non_breaking_spaces", 0)
    assert finding.quote == "Section  4"  # both spaces, exactly as in the document
    assert finding.quote in doc.paragraphs[0].text


def test_reference_split_across_runs_is_found(new_doc, parse):
    paragraph = new_doc.add_paragraph("See Sec")
    paragraph.add_run("tion 4").bold = True
    assert [f.quote for f in non_breaking_spaces.check(parse(new_doc))] == ["Section 4"]


def test_reference_half_in_bold_is_found(new_doc, parse):
    paragraph = new_doc.add_paragraph()
    paragraph.add_run("Section").bold = True
    paragraph.add_run(" 4")
    assert [f.quote for f in non_breaking_spaces.check(parse(new_doc))] == ["Section 4"]


@pytest.mark.parametrize("text", ["Section  4", "5 January 2027"])
def test_one_suggestion_only(text):
    [edit] = non_breaking_spaces.suggest(text)
    assert edit.replacement == "\u00a0"


def test_same_mistake_twice_gives_two_findings(new_doc, parse):
    new_doc.add_paragraph("30 days or 30 days")
    assert [f.quote for f in non_breaking_spaces.check(parse(new_doc))] == ["30 days", "30 days"]


def test_headings_are_checked_and_tables_are_not(new_doc, parse):
    new_doc.add_heading("Fees under Section 4", level=1)
    new_doc.add_table(rows=1, cols=1).cell(0, 0).text = "30 days"
    findings = non_breaking_spaces.check(parse(new_doc))
    assert [(f.paragraph_index, f.quote) for f in findings] == [(0, "Section 4")]
