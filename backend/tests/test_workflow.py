"""Workflow tests: routing, the bad-input branch and human review. Fake LLM only."""
import pytest
from docx.shared import Pt

from docqa.config import LLMSettings, Routing, Settings
from docqa.llm_client import FakeBackend, LLMClient, LLMResponse, ToolCall, TransientLLMError
from docqa.models import CheckChoices
from docqa.workflow import apply_review, build_workflow, check_document

# engagement_letter_19 has a fake heading (paragraph 14) and a tracked change (paragraph 18).
DOC = "data/synthetic/dev/engagement_letter_19.docx"
LLM = LLMSettings(api_retries=1, backoff_seconds=0)


def report(*findings):
    call = ToolCall(id="call_0", name="report_findings", input={"findings": list(findings)})
    return LLMResponse(blocks=[call], stop_reason="tool_use", input_tokens=10, output_tokens=5)


def finding(index, quote, confidence):
    return {"paragraph_index": index, "quote": quote, "issue": "x", "suggested_fix": "y",
            "severity": "medium", "confidence": confidence}


def run(defined, cross, party, threshold=0.7):
    """Check DOC with one scripted report per LLM skill, in the order the skills run."""
    settings = Settings(llm=LLM, routing=Routing(confidence_threshold=threshold))
    client = LLMClient(backend=FakeBackend([defined, cross, party]), settings=LLM,
                       sleep=lambda seconds: None)
    return check_document(DOC, settings, client)


def test_graph_has_the_expected_steps():
    graph = build_workflow(Settings(), client=None).get_graph()
    assert {"parse", "rules", "llm_skills", "guardrails", "route", "report"} <= set(graph.nodes)


def test_confident_findings_reported_uncertain_ones_queued():
    result = run(
        report(finding(13, "section 3", 0.95)),  # confident -> report
        report(finding(4, "section 5", 0.40)),   # unsure -> review queue
        report(),
    )
    assert result.status == "needs_review"
    assert ("defined_terms", "section 3") in {(f.skill, f.quote) for f in result.findings}
    assert [(f.skill, f.quote) for f in result.review_queue] == [("cross_references", "section 5")]
    # Rule findings have confidence 1.0, so they always go straight to the report.
    assert {"heading_styles", "leftover_markup"} <= {f.skill for f in result.findings}


def test_all_confident_means_final():
    result = run(report(), report(finding(4, "section 5", 0.9)), report())
    assert result.status == "final" and result.review_queue == []


def test_threshold_comes_from_settings():
    result = run(report(), report(finding(4, "section 5", 0.9)), report(), threshold=0.95)
    assert [f.quote for f in result.review_queue] == ["section 5"]


def test_invented_finding_is_blocked_before_routing():
    result = run(report(finding(4, "clause 99", 0.3)), report(), report())
    assert result.review_queue == []  # a reviewer never sees it
    assert [b.finding.quote for b in result.blocked] == ["clause 99"]


@pytest.mark.parametrize("text", ["Pay the fee\twithin 30 days.", "Pay the fee\nwithin 30 days."],
                         ids=["tab", "line break"])
def test_rule_finding_survives_a_tab_or_line_break(new_doc, tmp_path, text):
    new_doc.add_paragraph().add_run(text).font.name = "Arial"  # house style is Calibri
    path = tmp_path / "sample.docx"
    new_doc.save(path)
    result = check_document(str(path), Settings(), client=None)
    assert [(f.skill, f.quote) for f in result.findings] == [("font_and_size", text)]
    assert result.blocked == []


def font_findings(document, tmp_path, font, size, choices=None):
    """Quotes the font rule reports for one paragraph in the given font."""
    run = document.add_paragraph().add_run("The fee is due.")
    run.font.name, run.font.size = font, Pt(size)
    path = tmp_path / "sample.docx"
    document.save(path)
    result = check_document(str(path), Settings(), client=None, choices=choices)
    return [f.quote for f in result.findings if f.skill == "font_and_size"]


@pytest.mark.parametrize("font, size, matching, other", [
    ("Arial", 10, "arial_10", "times_new_roman_12"),
    ("Times New Roman", 12, "times_new_roman_12", "arial_10"),
    ("Calibri", 11, "calibri_11", "arial_10"),
])
def test_font_choice_sets_the_expected_font(new_doc, tmp_path, font, size, matching, other):
    def found(choice):
        choices = CheckChoices(document_type="us", font=choice)
        return font_findings(new_doc, tmp_path, font, size, choices)

    assert found(matching) == []
    assert found(other) == ["The fee is due."] * 2  # each call adds one paragraph


@pytest.mark.parametrize("choice", ["arial_10", "times_new_roman_12", "calibri_11"])
def test_document_in_any_other_font_is_accepted(new_doc, tmp_path, choice):
    new_doc.add_paragraph().add_run("The fee is due.").font.name = "Georgia"
    path = tmp_path / "sample.docx"
    new_doc.save(path)
    result = check_document(str(path), Settings(), client=None,
                            choices=CheckChoices(document_type="us", font=choice))
    assert result.status == "final" and result.error is None
    assert [f.skill for f in result.findings] == ["font_and_size"]


@pytest.mark.parametrize("font, size, expected", [
    ("Calibri", 11, []),
    ("Arial", 10, ["The fee is due."]),
])
def test_without_choices_the_config_font_is_used(new_doc, tmp_path, font, size, expected):
    assert font_findings(new_doc, tmp_path, font, size) == expected


@pytest.mark.parametrize("choices, expected", [
    (CheckChoices(document_type="us", font="arial_10"), ["30 days."]),
    (None, []),
], ids=["choices", "no choices"])
def test_new_checks_need_choices(new_doc, tmp_path, choices, expected):
    new_doc.add_paragraph("Pay within 30 days.")
    path = tmp_path / "sample.docx"
    new_doc.save(path)
    result = check_document(str(path), Settings(), client=None, choices=choices)
    assert [f.quote for f in result.findings if f.skill == "non_breaking_spaces"] == expected


@pytest.mark.parametrize("choices, expected", [
    (CheckChoices(document_type="us", font="calibri_11"), ["ends. The"]),
    (CheckChoices(document_type="european", font="calibri_11"), ["starts.  It"]),
    (None, []),
], ids=["us", "european", "no choices"])
def test_document_type_decides_the_spacing_findings(new_doc, tmp_path, choices, expected):
    new_doc.add_paragraph("One ends. The next starts.  It is short.")
    path = tmp_path / "sample.docx"
    new_doc.save(path)
    result = check_document(str(path), Settings(), client=None, choices=choices)
    assert [f.quote for f in result.findings if f.skill == "spacing"] == expected


def test_bad_input_takes_the_short_branch(tmp_path):
    path = tmp_path / "notes.txt"
    path.write_text("hello")
    result = check_document(str(path), Settings(), client=None)
    assert result.status == "rejected_input"
    assert "Only .docx" in result.error
    assert result.findings == []


def test_llm_down_gives_partial_rules_only_report():
    settings = Settings(llm=LLM)
    client = LLMClient(backend=FakeBackend([TransientLLMError("down")] * 2), settings=LLM,
                       sleep=lambda seconds: None)
    result = check_document(DOC, settings, client)
    assert result.partial and result.status == "final"
    assert {f.skill for f in result.findings} == {"heading_styles", "leftover_markup"}


def test_review_decisions_finalise_the_report():
    result = run(
        report(finding(13, "section 3", 0.5)),
        report(finding(4, "section 5", 0.4)),
        report(),
    )
    assert len(result.review_queue) == 2
    before = len(result.findings)

    half = apply_review(result, {0: True})  # accept the first, leave the second
    assert half.status == "needs_review" and len(half.review_queue) == 1
    assert len(half.findings) == before + 1

    done = apply_review(half, {0: False})  # reject the remaining one
    assert done.status == "final" and done.review_queue == []
    assert len(done.findings) == before + 1


def test_very_low_confidence_is_dismissed_not_queued():
    result = run(
        report(finding(13, "section 3", 0.05)),  # model is effectively saying "not an issue"
        report(finding(4, "section 5", 0.40)),   # unsure -> queue
        report(),
    )
    assert [f.quote for f in result.dismissed] == ["section 3"]
    assert [f.quote for f in result.review_queue] == ["section 5"]
    assert "section 3" not in {f.quote for f in result.findings}


def test_floor_of_zero_turns_dismissal_off():
    settings = Settings(llm=LLM, routing=Routing(discard_below=0.0))
    client = LLMClient(backend=FakeBackend([report(finding(13, "section 3", 0.05)), report(), report()]),
                       settings=LLM, sleep=lambda seconds: None)
    result = check_document(DOC, settings, client)
    assert result.dismissed == [] and [f.quote for f in result.review_queue] == ["section 3"]


# Advice on a wrong font ----------------------------------------------------------

CLEAR = "Clear the direct formatting on this text."
CHANGE_NORMAL = "Change the Normal style to Times New Roman 12 pt."


@pytest.fixture
def font_advice(tmp_path):
    """The advice for each wrong font in a document, for a user who chose Times New Roman 12."""
    def _advice(document, choices=CheckChoices(document_type="us", font="times_new_roman_12")):
        path = tmp_path / "fonts.docx"
        document.save(path)
        result = check_document(str(path), Settings(), client=None, choices=choices)
        return [f.suggested_fix for f in result.findings if f.skill == "font_and_size"]
    return _advice


def set_normal(document, font="Times New Roman", size=12):
    document.styles["Normal"].font.name, document.styles["Normal"].font.size = font, Pt(size)


@pytest.mark.parametrize("font, size", [("Arial", None), (None, 14), ("Arial", 14)])
def test_text_changed_by_hand_is_told_to_clear_the_formatting(new_doc, font_advice, font, size):
    set_normal(new_doc)
    run = new_doc.add_paragraph().add_run("The fee is due.")
    run.font.name, run.font.size = font, Pt(size) if size else None
    assert font_advice(new_doc) == [CLEAR]


@pytest.mark.parametrize("font, size", [("Calibri", 12), ("Times New Roman", 11), ("Calibri", 11)])
def test_wrong_style_is_named_with_the_chosen_font(new_doc, font_advice, font, size):
    set_normal(new_doc, font, size)
    new_doc.add_paragraph("The fee is due.")
    assert font_advice(new_doc) == [CHANGE_NORMAL]


def test_advice_follows_the_chosen_font(new_doc, font_advice):
    new_doc.add_paragraph("The fee is due.")  # Normal is Calibri 11
    assert font_advice(new_doc, CheckChoices(document_type="us", font="arial_10")) == [
        "Change the Normal style to Arial 10 pt."]


@pytest.mark.parametrize("font, size", [
    ("Arial", None),  # clearing the font alone would leave Calibri 11
    ("Times New Roman", 14),  # the right font by hand hides a wrong style
])
def test_wrong_text_on_a_wrong_style_gets_both(new_doc, font_advice, font, size):
    run = new_doc.add_paragraph().add_run("The fee is due.")
    run.font.name, run.font.size = font, Pt(size) if size else None
    assert font_advice(new_doc) == [f"{CLEAR} {CHANGE_NORMAL}"]


def test_right_font_by_hand_with_a_wrong_size_from_the_style(new_doc, font_advice):
    new_doc.add_paragraph().add_run("The fee is due.").font.name = "Times New Roman"  # size 11 from Normal
    assert font_advice(new_doc) == [CHANGE_NORMAL]


def test_another_style_is_named(new_doc, font_advice):
    set_normal(new_doc)
    new_doc.styles["Body Text"].font.name = "Arial"
    new_doc.add_paragraph("The fee is due.", style="Body Text")
    assert font_advice(new_doc) == ["Change the Body Text style to Times New Roman 12 pt."]


def test_a_style_that_inherits_the_wrong_font_is_named(new_doc, font_advice):
    new_doc.add_paragraph("The fee is due.", style="Body Text")  # based on Normal, which is Calibri 11
    assert font_advice(new_doc) == ["Change the Body Text style to Times New Roman 12 pt."]


@pytest.mark.parametrize("name", ["inherit", "initial", "Inherit", "unset", "sans-serif"])
def test_css_word_as_a_font_name_is_explained(new_doc, tmp_path, name):
    set_normal(new_doc)
    new_doc.add_paragraph().add_run("Copied from a page").font.name = name
    new_doc.add_paragraph().add_run("In a real font").font.name = "Initial Gothic"
    path = tmp_path / "fonts.docx"
    new_doc.save(path)
    result = check_document(str(path), Settings(), client=None,
                            choices=CheckChoices(document_type="us", font="times_new_roman_12"))
    pasted, real = [f for f in result.findings if f.skill == "font_and_size"]
    assert pasted.quote == "Copied from a page"
    assert pasted.issue == ("This text has no real font name, probably because it was pasted "
                            "from a web page.")
    assert pasted.suggested_fix == CLEAR
    assert real.issue == "Body text is in Initial Gothic 12 pt; house style is Times New Roman 12 pt."


@pytest.mark.parametrize("size, words", [(11, "Arial 11 pt"), (10.5, "Arial 10.5 pt")])
def test_whole_sizes_have_no_decimals(new_doc, tmp_path, size, words):
    run = new_doc.add_paragraph().add_run("The fee is due.")
    run.font.name, run.font.size = "Arial", Pt(size)
    new_doc.save(tmp_path / "fonts.docx")

    def issue(choices):
        [finding] = check_document(str(tmp_path / "fonts.docx"), Settings(), client=None, choices=choices).findings
        return finding.issue
    assert words in issue(CheckChoices(document_type="us", font="times_new_roman_12"))
    assert f"Arial {float(size)} pt" in issue(None)  # the saved evaluation results have this wording


def test_without_choices_the_font_advice_is_as_before(new_doc, font_advice):
    new_doc.add_paragraph().add_run("The fee is due.").font.name = "Arial"
    assert font_advice(new_doc, None) == ["Clear the direct formatting so the text follows the Normal style."]
