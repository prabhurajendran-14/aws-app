"""Text the user types in place of the highlighted words."""
import pytest
from word_xml import TAB, field, inserted, link, paragraph, real, run, show, text_box

from docqa.review.models import Place, SavedFinding, TextEdit
from docqa.review.safety import check_edits
from docqa.review.typed_text import (
    MAX_TYPED,
    TypedTextError,
    cannot_type,
    final_text,
    overlap,
    typed_edits,
)
from docqa.review.word_text import apply_edits, characters


def text_of(p):
    return "".join(c.value for c in characters(p))


def place_of(text, quote):
    start = text.index(real(quote))
    return Place(start=start, end=start + len(quote), exact=True)


def type_over(text, quote, typed, document_type="european", is_heading=False):
    finding = SavedFinding(id=5, route="reported", skill="defined_terms", paragraph_index=2, quote=quote,
                           issue="x", suggested_fix="y", severity="low", confidence=0.9, context=text)
    place = place_of(text, quote)
    edits = typed_edits(text, finding, place, real(typed), document_type, is_heading)
    assert {(e.finding_id, e.paragraph_index, e.spaces_only) for e in edits} == {(5, 2, False)}
    return edits, place


CASES = {
    "two parts": ([run("the "), run("Halberd", bold=True), run(" Consulting Ltd")],
                  "Halberd Consulting", "Halbert Consultants", "[the ]B[Halbert][ Consultants Ltd]"),
    "one word in two parts": ([run("Hal"), run("berd", bold=True), run(" pays")],
                              "Halberd", "Halbert", "[Hal]B[bert][ pays]"),
    "link": ([run("see "), link(run("section 5"))], "section 5", "section 6", "[see ]L[section 6]"),
    "insertion": ([inserted(run("the Provider")), run(" pays")], "the Provider", "the Supplier",
                  "I[the Supplier][ pays]"),
    "existing spaces stay": ([run("see section°5 now")], "section°5", "clause 7 and 8",
                             "[see clause°7 and 8 now]"),
    "new spaces follow the rules": ([run("under "), run("the terms", bold=True)], "the terms",
                                    "Section  4 and   the terms", "[under ]B[Section°4 and the terms]"),
    "fewer words": ([run("pay "), run("the Supplier", bold=True), run(" Ltd now")], "the Supplier Ltd",
                    "Supplier", "[pay ]B[Supplier][ now]"),
    "more words at the end": ([run("the "), run("Provider", bold=True), run(" pays")], "Provider",
                              "Provider and Buyer", "[the ]B[Provider and Buyer][ pays]"),
    "emoji before": ([run("🙂 the Provider", bold=True), run(" pays")], "Provider", "Supplier",
                     "B[🙂 the Supplier][ pays]"),
    "spaces around are trimmed": ([run("the Provider pays")], "Provider", "  Supplier ",
                                  "[the Supplier pays]"),
    "markup is only text": ([run("the Provider pays")], "Provider", "<b>A & B</b>",
                            "[the <b>A & B</b> pays]"),
}


@pytest.mark.parametrize("parts, quote, typed, expected", CASES.values(), ids=CASES)
def test_typed_words_take_the_place_and_formatting(parts, quote, typed, expected):
    p = paragraph(*parts)
    edits, _ = type_over(text_of(p), quote, typed)
    assert check_edits(p, edits) is None
    apply_edits(p, edits)
    assert show(p) == expected


@pytest.mark.parametrize("parts, quote, typed, expected", CASES.values(), ids=CASES)
def test_final_text_can_be_typed_again(parts, quote, typed, expected):
    text = text_of(paragraph(*parts))
    edits, place = type_over(text, quote, typed)
    final = final_text(text, place, edits)
    assert final in real(expected.replace("][", "").replace("]B[", ""))
    assert type_over(text, quote, final)[0] == edits


@pytest.mark.parametrize("document_type, final", [("us", "Fee.  It is"), ("european", "Fee. It is")])
def test_new_sentence_gets_the_spaces_of_the_document_type(document_type, final):
    text = "the Charge due now"
    edits, place = type_over(text, "Charge", "Fee. It is", document_type)
    assert final_text(text, place, edits) == final


def test_heading_gets_no_second_space():
    text = "Charge due"
    edits, place = type_over(text, "Charge", "Fee. It is", "us", is_heading=True)
    assert final_text(text, place, edits) == "Fee. It is"


@pytest.mark.parametrize("typed, reason", [
    ("", "empty"), ("  ° ", "empty"), ("Provider", "same"), ("a\tb", "one line"), ("a\nb", "one line"),
    ("a\x00b", "one line"), ("a\ud800b", "one line"), ("a\u2028b", "one line"), ("a\uffffb", "one line"),
    ("x" * (MAX_TYPED + 1), "500 characters"),
], ids=["empty", "only spaces", "same", "tab", "line break", "null", "half an emoji", "line separator",
        "not a character", "too long"])
def test_typed_text_that_is_not_allowed(typed, reason):
    with pytest.raises(TypedTextError, match=reason):
        type_over("the Provider pays", "Provider", typed)


def test_longest_typed_text_is_allowed():
    assert MAX_TYPED == 500
    assert type_over("the Provider pays", "Provider", "x" * MAX_TYPED)


def test_changing_only_the_spaces_is_the_same_text():
    with pytest.raises(TypedTextError, match="same"):
        type_over("see section 5 now", "section 5", "section   5")


def test_typed_placeholder_is_refused():
    with pytest.raises(TypedTextError, match="contains a placeholder"):
        type_over("the Provider pays", "Provider", "TBC")
    assert type_over("TBC, the Provider pays", "Provider", "Supplier")  # it was there before


def test_problem_just_outside_the_typed_words_is_refused():
    with pytest.raises(TypedTextError, match="outside the highlighted words"):
        type_over("within some days of it", "some", "30")


def test_problem_that_was_there_before_is_no_reason_to_refuse():
    assert type_over("within 30 days the  Provider pays", "Provider", "Supplier")


@pytest.mark.parametrize("parts, place, reason", [
    ([run("the Fee")], Place(start=0, end=7, exact=False), "not in the text"),
    ([run("Fee or Fee")], Place(start=0, end=3, exact=True, repeated=True), "more than once"),
    ([field(run("Fee"))], Place(start=0, end=3, exact=True), "Word fills in"),
    ([text_box("Fee")], Place(start=0, end=3, exact=True), "text box"),
    ([run("the") + TAB + run("Fee")], Place(start=0, end=7, exact=True), "tab"),
], ids=["not placed", "repeated", "field", "text box", "tab"])
def test_typing_is_not_possible_here(parts, place, reason):
    assert reason in cannot_type(paragraph(*parts), place)


def test_typing_is_possible():
    assert cannot_type(paragraph(run("the "), link(run("Fee"))), Place(start=0, end=7, exact=True)) is None


@pytest.mark.parametrize("a, b, expected", [
    ((3, 5), (4, 6), True), ((3, 5), (3, 5), True), ((3, 8), (4, 5), True),
    ((3, 5), (5, 6), False), ((3, 5), (5, 5), False), ((3, 5), (3, 3), False),
    ((3, 3), (3, 3), True), ((3, 5), (4, 4), True),
])
def test_overlap(a, b, expected):
    def edit(span, paragraph_index=0):
        return TextEdit(finding_id=1, paragraph_index=paragraph_index, start=span[0], end=span[1],
                        replacement="x", spaces_only=False)
    assert overlap(edit(a), edit(b)) is overlap(edit(b), edit(a)) is expected
    assert not overlap(edit(a), edit(b, paragraph_index=1))
