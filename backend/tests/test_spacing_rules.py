"""Checks on spaces. In the examples ° is a non-breaking space and · an ordinary one."""
import time

import pytest
from docx.oxml import OxmlElement

from docqa.skills.rules import non_breaking_spaces, spacing


def real(text: str) -> str:
    return text.replace("°", "\u00a0").replace("·", " ")


def apply(text: str, edits) -> str:
    for edit in sorted(edits, key=lambda e: e.start, reverse=True):
        text = text[:edit.start] + edit.replacement + text[edit.end:]
    return text


def fastest(function, *args) -> float:
    """The best of three runs in processor seconds, so a busy computer does not fail a speed test."""
    times = []
    for _ in range(3):
        start = time.process_time()
        function(*args)
        times.append(time.process_time() - start)
    return min(times)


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
    ("paragraph (2) applies", "paragraph°(2)°applies"),
    ("condition (1) is met", "condition (1)°is met"),
    ("item (12) applies", "item (12)°applies"),
    ("clause (3) applies", "clause°(3)°applies"),
    ("section (3) applies", "section°(3)°applies"),
    ("Part (2) applies", "Part (2)°applies"),
    ("point (4) applies", "point (4)°applies"),
    ("step (5) follows", "step (5)°follows"),
    ("note (6) explains", "note (6)°explains"),
    ("(1) the Supplier", "(1)°the Supplier"),
    ("paragraph (2)(a) applies", "paragraph°(2)(a)°applies"),
    ("(1) hire fifty (50), and (2) pay", "(1)°hire fifty (50), and (2)°pay"),
    ("paragraphs (1) and (2) apply", "paragraphs°(1) and (2) apply"),
    ("paragraph (a) and paragraph (b) apply", "paragraph°(a) and paragraph°(b)°apply"),
    ("paragraph (a) and the Schedule", "paragraph°(a) and the Schedule"),
    ("paragraph (2) and the Schedule", "paragraph°(2) and the Schedule"),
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
    ("30 calendar months", "30°calendar months"),
    ("2 working weeks", "2°working weeks"),
    ("24 business hours", "24°business hours"),
    ("3 calendar years", "3°calendar years"),
    ("six (6) calendar months", "six (6)°calendar months"),
    ("send Schedule 3 calendar months before", "send Schedule 3°calendar months before"),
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
    "thirty (30) units",
    "Twenty-five (25) units",
    "one hundred (100) units",
    "one hundred and twenty (120) units",
    "thirty(30) units",
    "30 (30) units",
    "a loss of (25) compared with",
    "a loss of (10) and (25) compared with",
    "Call (020) 7946 0000",
    "the counterpart (2) applies",
    "at least one (1) of them",
    "one (1) or more units",
    "conditions (a) and (b) are met",
    "conditions (a) or (b) are met",
    "conditions (a) to (c) are met",
    "(a) or (b)",
    "(a), (b) and (c) are met",
    "items (1) and (2) are met",
    "items (a), (b) and (c) are due",
    "items (1), (2) and (3) are due",
    "items (1) and (a) are due",
    "items (1) to (3) are due",
    "Section°4(a) the Supplier",
    "Section°4(2) the Supplier",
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
    assert non_breaking_spaces.suggest(text) == []
    assert fastest(non_breaking_spaces.suggest, text) < 2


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


# spacing -------------------------------------------------------------------

DOCUMENT_TYPES = ["us", "european"]

# (text, US result, European result)
SPACING_EXAMPLES = [
    # sentence ends: two spaces for US, one for European
    ("It ends. The next starts", "It ends.··The next starts", "It ends. The next starts"),
    ("It ends.··The next starts", "It ends.··The next starts", "It ends.·The next starts"),
    ("It ends.···The next starts", "It ends.··The next starts", "It ends.·The next starts"),
    ("as follows: the fee", "as follows:··the fee", "as follows: the fee"),
    ("as follows:··the fee", "as follows:··the fee", "as follows:·the fee"),
    ("Is it due? The fee", "Is it due?··The fee", "Is it due? The fee"),
    ("Is it due?··The fee", "Is it due?··The fee", "Is it due?·The fee"),
    ('the "Fee." The Supplier', 'the "Fee."··The Supplier', 'the "Fee." The Supplier'),
    ("the “Fee.”··The Supplier", "the “Fee.”··The Supplier", "the “Fee.”·The Supplier"),
    ("(see below.) The fee", "(see below.)··The fee", "(see below.) The fee"),
    ("(the “Fee.”) The Supplier", "(the “Fee.”)··The Supplier", "(the “Fee.”) The Supplier"),
    ('It ends. "The next', 'It ends.··"The next', 'It ends. "The next'),
    ("It ends. (See below", "It ends.··(See below", "It ends. (See below"),
    ("It ends. 5 people came", "It ends.··5 people came", "It ends. 5 people came"),
    ("See Section°4. The fee", "See Section°4.··The fee", "See Section°4. The fee"),
    ("under Section°4(a). The fee", "under Section°4(a).··The fee", "under Section°4(a). The fee"),
    ("It grew 4.2. The fee", "It grew 4.2.··The fee", "It grew 4.2. The fee"),
    ("See www.example.com. The fee", "See www.example.com.··The fee", "See www.example.com. The fee"),
    ("It is the Supplier's. The fee", "It is the Supplier's.··The fee", "It is the Supplier's. The fee"),
    ("It is the Supplier’s. The fee", "It is the Supplier’s.··The fee", "It is the Supplier’s. The fee"),
    ("Present: R. Penhale", "Present:··R. Penhale", "Present: R. Penhale"),
    ("By:··____", "By:·____", "By:·____"),  # only a blank line follows
    ("By:··____ (the Supplier)", "By:·____ (the Supplier)", "By:·____ (the Supplier)"),
    ("shall: (a)°deliver", "shall:··(a)°deliver", "shall: (a)°deliver"),
    ("One. Two: three? Four", "One.··Two:··three?··Four", "One. Two: three? Four"),
    # any other run of spaces becomes one
    ("The···Supplier··shall", "The·Supplier·shall", "The·Supplier·shall"),
    ("the fee,··which", "the fee,·which", "the fee,·which"),
    ("the fee;··and", "the fee;·and", "the fee;·and"),
    ("Stop!··Now", "Stop!·Now", "Stop!·Now"),
    ("4.2··The Supplier", "4.2·The Supplier", "4.2·The Supplier"),
    # not the end of a sentence, so two spaces become one
    ("e.g.··this", "e.g.·this", "e.g.·this"),
    ("i.e.··That", "i.e.·That", "i.e.·That"),
    ("No.··5", "No.·5", "No.·5"),
    ("U.S.··law", "U.S.·law", "U.S.·law"),
    ("Acme Ltd.··shall", "Acme Ltd.·shall", "Acme Ltd.·shall"),
    ("(Acme Ltd.)··shall", "(Acme Ltd.)·shall", "(Acme Ltd.)·shall"),
    ('Acme Ltd.··(the "Supplier")', 'Acme Ltd.·(the "Supplier")', 'Acme Ltd.·(the "Supplier")'),
    ("5 p.m.··on", "5 p.m.·on", "5 p.m.·on"),
    ("Prof.··Smith", "Prof.·Smith", "Prof.·Smith"),
    ("Gen.··Smith", "Gen.·Smith", "Gen.·Smith"),
    ("signed by J.··Smith", "signed by J.··Smith", "signed by J.·Smith"),  # could be either
    ("approx.··5", "approx.·5", "approx.·5"),
    # paragraph numbers
    ("1.··The Supplier", "1.·The Supplier", "1.·The Supplier"),
    ("2.1.··Fees", "2.1.·Fees", "2.1.·Fees"),
    ("a.··Payment", "a.·Payment", "a.·Payment"),
    ("iv.··Term", "iv.·Term", "iv.·Term"),
    ("1. The fee. The term", "1. The fee.··The term", "1. The fee. The term"),
    # could be either, so US keeps one or two and never more
    ("Acme Ltd.··The Supplier", "Acme Ltd.··The Supplier", "Acme Ltd.·The Supplier"),
    ("Acme Ltd.···The Supplier", "Acme Ltd.·The Supplier", "Acme Ltd.·The Supplier"),
    ("Schedule°B.··The fee", "Schedule°B.··The fee", "Schedule°B.·The fee"),
    ("5 p.m.··The meeting", "5 p.m.··The meeting", "5 p.m.·The meeting"),
    # ordinary and non-breaking spaces mixed count as a run of spaces
    ("sold worldwide.°·We ship", "sold worldwide.°·We ship", "sold worldwide.·We ship"),
    ("sold worldwide.·°We ship", "sold worldwide.·°We ship", "sold worldwide.·We ship"),
    ("sold worldwide.·°·We ship", "sold worldwide.··We ship", "sold worldwide.·We ship"),
    ("the°·fee", "the·fee", "the·fee"),
    ("e.g.°·this", "e.g.·this", "e.g.·this"),
    ("1.°·The Supplier", "1.·The Supplier", "1.·The Supplier"),
    # next to a tab or line break
    ("The··fee.··\nThe··term", "The·fee.··\nThe·term", "The·fee.··\nThe·term"),
]


@pytest.mark.parametrize("before, us, european", SPACING_EXAMPLES)
def test_spacing_for_each_document_type(before, us, european):
    text = real(before)
    assert apply(text, spacing.suggest(text, "us")) == real(us)
    assert apply(text, spacing.suggest(text, "european")) == real(european)


SPACING_LEFT_ALONE = [
    # not the end of a sentence
    "e.g. this",
    "(e.g. this)",
    "i.e. that",
    "No. 5",
    "Nos. 5 and 6",
    "invoice no. 5",
    "App. B",
    "Vol. II",
    "Art. IV",
    "Order No. [●]",
    "Order No. ____",
    "Messrs. Smith",
    "Tel. 020 7946 0000",
    "the Trade Dept. The fee",
    "Smith et al. The fee",
    "signed by 'J. Smith'",
    "U.S. law",
    "the U.S. Government",
    "J. Smith",
    "signed by J. R. Smith",
    "Mr. Smith",
    "Mr.°Smith",
    "Prof. Smith",
    "Gen. Smith",
    "Rev. Smith",
    "Hon. Smith",
    "St. Mary",
    "By: ____",
    "By: ____·",
    "By: ____\tDate: ____",
    "By: ____\nDate: ____",
    "By: ____ (the Supplier)",
    "By: ____ Date: ____",
    "The fee\n··is due",
    "The fee.\n·····The term",
    "··The fee",
    "·····The fee",
    "··",
    "Acme Ltd. shall",
    "Acme Ltd. The Supplier",
    'Acme Inc. (the "Supplier")',
    "Acme Pty. Ltd. shall",
    "5 p.m. on",
    "5 p.m. The meeting",
    "at 10:30 today",
    "4.2 per cent",
    "see https://example.com/a:b?c=d today",
    "see www.example.com today",
    "on Jan. 5",
    "wait... The fee",
    "wait . . . The fee",
    "wait…. The fee",
    "dept. of trade",  # an abbreviation that is not listed, but a small letter follows
    'asked "Is it due?" and left',
    "Schedule°B. The fee",
    # paragraph numbers
    "1. The Supplier",
    "12. The Supplier",
    "2.1. Fees",
    "2.1.3. Fees",
    "a. Payment",
    "A. Payment",
    "iv. Term",
    "(a). The Supplier",
    "1). The Supplier",
    "IV. Term",
    "Recitals\n1. The Supplier",
    "Section°1. The Supplier",
    "as follows:\n(a)°deliver",
    # no spaces to correct
    "due.\tThe",
    "due.\nThe",
    "due.The",
    "Stop!·Now",
    "It ends.",
    "It ends.·",
    "It ends.····",
    "The fee··",
    "The fee··\tis",
    "due.°The",  # someone put the non-breaking space there on purpose
    "the°fee",
    "the°°fee",  # nothing ordinary in it, so it is no mix
    "°·The fee",
    "It ends.°·",
    "",
    "···",
]


@pytest.mark.parametrize("document_type", DOCUMENT_TYPES)
@pytest.mark.parametrize("text", SPACING_LEFT_ALONE)
def test_spacing_is_left_alone(text, document_type):
    assert spacing.suggest(real(text), document_type) == []


@pytest.mark.parametrize("text, corrected", [
    ("Section··4", "Section°4"),
    ("Dr.··Smith", "Dr.°Smith"),
    ("Section°·4", "Section°4"),
    ("within 30·°days", "within 30°days"),
    ("30··business days", "30°business days"),
    ("condition (a)··is met", "condition (a)°is met"),
])
@pytest.mark.parametrize("document_type", DOCUMENT_TYPES)
def test_non_breaking_check_wins(text, corrected, document_type):
    text = real(text)
    assert spacing.suggest(text, document_type) == []
    assert apply(text, non_breaking_spaces.suggest(text)) == real(corrected)


ALL_EXAMPLES = [real(text) for text in (
    *(before for before, _ in NBSP_CHANGES), *NBSP_LEFT_ALONE,
    *(before for before, _, _ in SPACING_EXAMPLES), *SPACING_LEFT_ALONE,
    "Dr.··Smith paid.·Section··4 applies:·(a)··the fee;··and (b) 30··days.···The··end.··",
)]


@pytest.mark.parametrize("document_type", DOCUMENT_TYPES)
@pytest.mark.parametrize("double", [False, True], ids=["as written", "all spaces doubled"])
def test_checks_agree_on_every_example(document_type, double):
    for text in ALL_EXAMPLES:
        if double:
            text = text.replace(" ", "  ")
        first = non_breaking_spaces.suggest(text)
        second = spacing.suggest(text, document_type)
        assert not {e.start for e in first} & {e.start for e in second}, text  # one suggestion per space

        corrected = apply(text, first + second)
        assert "".join(corrected.split()) == "".join(text.split()), text  # only spaces change
        assert non_breaking_spaces.suggest(corrected) == [], text
        assert spacing.suggest(corrected, document_type) == [], text


@pytest.mark.parametrize("document_type, quotes", [("us", ["ends. The"]), ("european", ["starts.  It"])])
def test_spacing_finding_quotes_the_document(new_doc, parse, document_type, quotes):
    new_doc.add_paragraph("One ends. The next starts.  It is short.")
    findings = spacing.check(parse(new_doc), document_type)
    assert [f.quote for f in findings] == quotes
    assert {(f.skill, f.paragraph_index) for f in findings} == {("spacing", 0)}


def test_sentence_end_split_across_formatting_is_found(new_doc, parse):
    paragraph = new_doc.add_paragraph()
    paragraph.add_run("It ends.").bold = True
    paragraph.add_run(" ")
    paragraph.add_run("The next").italic = True
    assert [f.quote for f in spacing.check(parse(new_doc), "us")] == ["ends. The"]


def test_spaces_split_across_formatting_are_one_gap(new_doc, parse):
    paragraph = new_doc.add_paragraph()
    paragraph.add_run("It ends. ").bold = True
    paragraph.add_run(" The next")
    doc = parse(new_doc)
    assert spacing.check(doc, "us") == []
    assert [f.quote for f in spacing.check(doc, "european")] == ["ends.  The"]


@pytest.mark.parametrize("document_type", DOCUMENT_TYPES)
def test_headings_and_tables_are_not_checked_for_spacing(new_doc, parse, document_type):
    new_doc.add_heading("The  fee. The  term", level=1)
    new_doc.add_table(rows=1, cols=1).cell(0, 0).text = "The  fee"
    assert spacing.check(parse(new_doc), document_type) == []


def test_inserted_text_is_checked_and_deleted_text_is_not(new_doc, parse):
    paragraph = new_doc.add_paragraph("The fee")
    for tag, text_tag, text in [("w:ins", "w:t", " is  due"), ("w:del", "w:delText", " was  paid")]:
        change, run, content = OxmlElement(tag), OxmlElement("w:r"), OxmlElement(text_tag)
        content.text = text
        content.set("{http://www.w3.org/XML/1998/namespace}space", "preserve")
        run.append(content)
        change.append(run)
        paragraph._p.append(change)
    assert [f.quote for f in spacing.check(parse(new_doc), "us")] == ["is  due"]


@pytest.mark.parametrize("document_type", DOCUMENT_TYPES)
@pytest.mark.parametrize("text, count", [
    (" " * 100_000, 0),
    ("The" + " " * 100_000 + "fee", 1),
    ("It ends.   " * 25_000 + "The", 25_000),
], ids=["only spaces", "one gap", "many gaps"])
def test_spacing_is_fast_on_a_very_long_paragraph(text, count, document_type):
    assert len(spacing.suggest(text, document_type)) == count
    assert fastest(spacing.suggest, text, document_type) < 2
