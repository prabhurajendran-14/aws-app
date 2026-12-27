"""Where the app keeps its data is one setting, and a mistake in it stops the app at the start."""
import pytest
from fastapi.testclient import TestClient

from docqa.api import app, get_settings
from docqa.config import CONFIG_PATH, Settings, load_settings
from docqa.review.stores import FolderOriginalStore, open_originals


def test_no_test_can_reach_the_real_documents(nothing_of_this_computer):
    real = CONFIG_PATH.parent
    for settings in (Settings(), load_settings(), get_settings()):
        kept = settings.storage
        for path in (kept.database(), kept.uploads(), kept.working(), kept.log_path()):
            assert path.is_relative_to(nothing_of_this_computer) and not path.is_relative_to(real)


def test_a_laptop_needs_no_setting():
    settings = load_settings()
    assert settings.storage.kind == "local"
    assert isinstance(open_originals(settings), FolderOriginalStore)


def test_aws_with_both_names(monkeypatch):
    monkeypatch.setenv("DOCQA_STORAGE", "aws")
    monkeypatch.setenv("DOCQA_BUCKET", "made-up-files")
    monkeypatch.setenv("DOCQA_TABLE", "made-up-runs")
    storage = load_settings().storage
    assert (storage.kind, storage.bucket, storage.table) == ("aws", "made-up-files", "made-up-runs")


@pytest.mark.parametrize("values, message", [
    ({"DOCQA_STORAGE": "aws", "DOCQA_TABLE": "t"}, "DOCQA_BUCKET is not set"),
    ({"DOCQA_STORAGE": "aws", "DOCQA_BUCKET": "b", "DOCQA_TABLE": ""}, "DOCQA_TABLE is not set"),
    ({"DOCQA_STORAGE": "aws"}, "DOCQA_BUCKET and DOCQA_TABLE are not set"),
    ({"DOCQA_STORAGE": "s3"}, "'local' or 'aws'"),
], ids=["no bucket", "empty table", "neither", "unknown"])
def test_the_app_does_not_start_with_a_wrong_setting(monkeypatch, values, message):
    for name, value in values.items():
        monkeypatch.setenv(name, value)
    with pytest.raises(ValueError, match=message), TestClient(app):
        pass
