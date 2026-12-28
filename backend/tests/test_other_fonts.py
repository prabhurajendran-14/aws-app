"""The 40 evaluation documents in the two other fonts give the results that evaluation run E saved for Calibri 11.

Made from the saved documents, so the text is the one the AI has answered. The AI answers are the saved ones:
nothing calls the API. The evaluation itself stays in Calibri 11.
"""
import json

import pytest
import run_eval
from docx import Document
from docx.shared import Pt

from docqa.config import load_settings
from docqa.llm_client import ReplayClient
from docqa.models import FONT_STYLES, CheckChoices
from docqa.parser import parse_docx
from docqa.sample import SAVED_ANSWERS
from docqa.skills.llm.base import get_paragraphs, outline
from docqa.workflow import check_document

CALIBRI = FONT_STYLES["calibri_11"]


def change_font(source, target, style):
    """The same document in another font. A planted wrong font or size that would now be right becomes the one of
    Calibri 11, so it is wrong again."""
    document = Document(source)
    normal = document.styles["Normal"].font
    assert (normal.name, normal.size) == (CALIBRI.body_font, Pt(CALIBRI.body_size))
    normal.name, normal.size = style.body_font, Pt(style.body_size)
    for paragraph in document.paragraphs:
        for run in paragraph.runs:
            if run.font.name == style.body_font:
                run.font.name = CALIBRI.body_font
            if run.font.size == Pt(style.body_size):
                run.font.size = Pt(CALIBRI.body_size)
    document.save(target)


def comparable(findings):
    """Only the 8 scored checks. The sentences of the font check name the font, so they differ."""
    kept = []
    for finding in findings:
        if finding["skill"] in run_eval.ALL_SKILLS:
            leave_out = ("issue", "suggested_fix") if finding["skill"] == "font_and_size" else ()
            kept.append({key: value for key, value in finding.items() if key not in leave_out})
    return kept


@pytest.mark.parametrize("font", FONT_STYLES)
@pytest.mark.parametrize(("split", "count"), [("dev", 30), ("test", 10)])
def test_the_scored_checks_give_the_same_results_in_every_font(tmp_path, font, split, count):
    settings = load_settings()
    choices = CheckChoices(document_type="european", font=font)
    saved = json.loads((run_eval.RESULTS_DIR / f"run_E_{split}.json").read_text(encoding="utf-8"))["documents"]
    assert len(saved) == count
    planted = 0
    for expected in saved:
        name = f"{expected['doc_id']}.docx"
        original, document = run_eval.DATA_DIR / split / name, tmp_path / name
        change_font(original, document, choices.house_style())

        # The AI gets the same words, so its saved answers are right for this copy too.
        before, after = parse_docx(original), parse_docx(document)
        assert outline(after) == outline(before)
        assert get_paragraphs(after, 0, 99, 100) == get_paragraphs(before, 0, 99, 100)

        report = check_document(str(document), settings, ReplayClient.from_file(SAVED_ANSWERS, settings.llm), choices)
        assert report.failed_skills == {}
        for shown, wanted in ((report.findings + report.review_queue, expected["findings"]),
                              (report.dismissed, expected["dismissed"])):
            assert comparable(f.model_dump() for f in shown) == comparable(wanted), name
        planted += sum(skill == "font_and_size" for skill, _ in expected["found"])
    assert planted > 0  # so the planted font errors were really looked at
