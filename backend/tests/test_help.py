"""The Help page: every check has an entry, its examples are true, and its limits are the written ones."""
import pytest
from docx import Document as new_document
from fastapi.testclient import TestClient

from docqa.api import app, get_settings
from docqa.config import REPO_ROOT, Limits, Settings, load_settings
from docqa.models import HouseStyle
from docqa.parser import read_document
from docqa.review.checklist import CHECKS
from docqa.review.help import CHECK_HELP, KNOWN_LIMITS, help_page
from docqa.skills.llm import LLM_SKILLS
from docqa.skills.rules import CHECKLIST_SKILLS, font_and_size, non_breaking_spaces, placeholders, spacing

KNOWN_LIMITS_FILE = REPO_ROOT.parent / "docs" / "known-limits.md"


def test_every_check_has_a_help_entry():
    assert list(CHECK_HELP) == list(CHECKS)


def test_a_check_without_a_help_entry_is_noticed(monkeypatch):
    monkeypatch.setitem(CHECKS, "made_up_check", "Made-up check")
    with pytest.raises(KeyError, match="made_up_check"):
        help_page(Limits())


def test_names_and_ai_come_from_the_app():
    checks = help_page(Limits()).checks
    assert [(check.skill, check.name) for check in checks] == list(CHECKS.items())
    assert {check.skill for check in checks if check.by_ai} == set(LLM_SKILLS)


def test_what_the_app_can_do_is_true():
    done = {way: {check.skill for check in help_page(Limits()).checks if check.in_app == way}
            for way in ("fix", "type", "word")}
    assert done["type"] == set(LLM_SKILLS)
    assert done["fix"] == {*CHECKLIST_SKILLS, font_and_size.SKILL}
    assert done["word"] == set(CHECKS) - done["type"] - done["fix"]


@pytest.mark.parametrize("skill, suggest", [
    (non_breaking_spaces.SKILL, non_breaking_spaces.suggest),
    (spacing.SKILL, lambda text: spacing.suggest(text, "us")),
])
def test_examples_about_spaces_are_what_the_check_does(skill, suggest):
    entry = CHECK_HELP[skill]
    text = entry.example
    for edit in sorted(suggest(text), key=lambda edit: edit.start, reverse=True):
        text = text[:edit.start] + edit.replacement + text[edit.end:]
    assert text == entry.example_fixed != entry.example


def test_only_the_examples_about_spaces_show_a_fixed_text():
    assert {skill for skill, entry in CHECK_HELP.items() if entry.example_fixed} == set(CHECKLIST_SKILLS)


def test_placeholder_example_is_found():
    document = new_document()
    document.add_paragraph(CHECK_HELP[placeholders.SKILL].example)
    assert len(placeholders.check(read_document(document, "made-up"), HouseStyle())) == 1


def test_known_limits_are_the_written_ones():
    text = KNOWN_LIMITS_FILE.read_text(encoding="utf-8")
    part = text.split("## For people who check documents\n")[1].split("\n## For people who run the app\n")[0]
    written = [section.strip().split("\n\n") for section in part.split("### ")[1:]]
    assert [(limit.title, limit.text) for limit in KNOWN_LIMITS] == [(title, first) for title, first, *_ in written]


def test_long_documents_names_the_real_limits():
    settings = load_settings()
    [limit] = [limit for limit in KNOWN_LIMITS if limit.title == "Long documents"]
    assert f"{settings.limits.max_paragraphs:,} paragraphs" in limit.text
    assert f"only up to {settings.llm.longest_document}." in limit.text


def test_the_limits_online_are_the_real_ones():
    limits = load_settings().limits
    [limit] = [limit for limit in KNOWN_LIMITS if limit.title == "Online, only some documents a day"]
    assert f"at most {limits.max_checks_at_once} documents are checked at once" in limit.text
    assert f"and {limits.max_checks_per_day} a day" in limit.text


def test_help_through_the_api():
    app.dependency_overrides[get_settings] = lambda: Settings(limits=Limits(max_file_mb=7, max_paragraphs=300))
    try:
        answer = TestClient(app).get("/help")
    finally:
        app.dependency_overrides.clear()
    assert answer.status_code == 200
    assert (answer.json()["max_file_mb"], answer.json()["max_paragraphs"]) == (7, 300)
    assert len(answer.json()["checks"]) == 10
    assert answer.json()["known_limits"][0]["title"] == "Some parts of a document are not read"


def test_what_is_not_checked_comes_first():
    """The page shows the first four in Scope, under "What it does not check"."""
    assert [limit.title for limit in KNOWN_LIMITS[:4]] == [
        "Some parts of a document are not read", "Headings get fewer checks",
        "Only main clause numbers are checked", "Some checks are not built yet"]
