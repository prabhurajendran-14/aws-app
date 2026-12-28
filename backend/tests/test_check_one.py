"""The command-line check: with the two choices of the user, and without them as in the evaluation."""
import re

import check_one
import pytest
from word_xml import docx_with, in_font, paragraph


def checks(shown):
    """The checks that reported something, from lines such as "  [ 0] spacing  conf 1.00"."""
    return set(re.findall(r"^  \[ *\d+\] (\w+)", shown, re.M))


@pytest.fixture
def printed(tmp_path, monkeypatch, capsys):
    """What the script prints for one made-up paragraph in Arial 10. Nothing is saved or sent."""
    for name in ("LANGFUSE_PUBLIC_KEY", "LANGFUSE_SECRET_KEY"):
        monkeypatch.delenv(name, raising=False)
    document = tmp_path / "made-up.docx"
    document.write_bytes(docx_with(paragraph(in_font("Arial", 10, "The fee is due in 30 days. Pay it."))))

    def check(*options):
        check_one.main([str(document), "--rules-only", "--no-log", *options])
        return capsys.readouterr().out
    return check


def test_without_the_choices_it_checks_as_the_evaluation_does(printed):
    shown = printed()
    assert "Body text is in Arial 10.0 pt; house style is Calibri 11 pt." in shown
    assert checks(shown) == {"font_and_size"}


def test_with_both_choices_the_space_checks_run_and_the_font_is_the_chosen_one(printed):
    assert checks(printed("--type", "us", "--font", "arial_10")) == {"non_breaking_spaces", "spacing"}
    assert "house style is Times New Roman 12 pt." in printed("--type", "us", "--font", "times_new_roman_12")


def test_the_type_decides_the_spaces_after_a_sentence(printed):
    assert checks(printed("--type", "european", "--font", "arial_10")) == {"non_breaking_spaces"}


@pytest.mark.parametrize("options", [("--type", "us"), ("--font", "arial_10")])
def test_one_choice_alone_is_refused(printed, capsys, options):
    with pytest.raises(SystemExit):
        printed(*options)
    assert "--type and --font belong together" in capsys.readouterr().err


@pytest.mark.parametrize("options", [
    ("--type", "british", "--font", "arial_10"),
    ("--type", "us", "--font", "arial_11"),
])
def test_unknown_choices_are_refused(printed, capsys, options):
    with pytest.raises(SystemExit):
        printed(*options)
    assert "invalid choice" in capsys.readouterr().err
