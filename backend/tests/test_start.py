"""What the app needs before it starts, and what /health says about it."""
import socket
import traceback

import boto3
import pytest
from botocore.exceptions import ClientError, EndpointConnectionError
from conftest import BUCKET, TABLE
from fastapi.testclient import TestClient
from stored import saved_files, table_items

from docqa import config
from docqa.api import app
from docqa.review.aws_stores import aws_client

KEY = "made-up-api-key"
ACCOUNT = "123456789012"
NOT_ALLOWED = f"User: arn:aws:sts::{ACCOUNT}:assumed-role/made-up is not authorized on {BUCKET} and {TABLE}"
aws_only = pytest.mark.parametrize("storage_settings", ["aws"], indirect=True)


@pytest.fixture
def online(monkeypatch, storage_settings):
    """All settings that the container gets. The table and the bucket are the stand-ins of moto."""
    for name, value in {"DOCQA_STORAGE": "aws", "DOCQA_BUCKET": BUCKET, "DOCQA_TABLE": TABLE,
                        "DOCQA_ACCESS_CODE": "made-up-code-0001", "ANTHROPIC_API_KEY": KEY}.items():
        monkeypatch.setenv(name, value)
    return storage_settings


@pytest.fixture
def touched(monkeypatch):
    """What the app did after the check of what it needs. Deleting begins there."""
    done = []
    monkeypatch.setattr("docqa.api.prepare", lambda settings, now: done.append("prepare"))

    async def nothing(settings):
        done.append("delete")
    monkeypatch.setattr("docqa.api.keep_deleting", nothing)
    return done


def refused():
    """The words with which the app does not start, and everything that the server then prints."""
    with pytest.raises(RuntimeError) as error, TestClient(app):
        pass
    printed = "".join(traceback.format_exception(error.value))
    for private in (KEY, ACCOUNT, "arn:", BUCKET, TABLE):
        assert private not in printed
    return str(error.value)


@aws_only
def test_online_it_starts_with_everything(online, touched):
    before = table_items(online)
    with TestClient(app, base_url="https://testserver") as http:
        assert http.get("/health").json()["llm_configured"] is True
    assert "prepare" in touched
    assert table_items(online) == before == [] and saved_files(online) == {}  # looking leaves nothing behind


@aws_only
@pytest.mark.parametrize("key", [None, "", "  "])
def test_online_it_needs_an_api_key(online, touched, monkeypatch, key):
    if key is None:
        monkeypatch.delenv("ANTHROPIC_API_KEY")
    else:
        monkeypatch.setenv("ANTHROPIC_API_KEY", key)
    assert refused() == "The app cannot run online: ANTHROPIC_API_KEY is not set."
    assert touched == []


@aws_only
@pytest.mark.parametrize("name, words", [
    ("DOCQA_TABLE", "the table in DOCQA_TABLE cannot be used (ResourceNotFoundException)"),
    ("DOCQA_BUCKET", "the bucket in DOCQA_BUCKET cannot be used (NoSuchBucket)")])
def test_online_it_needs_its_table_and_bucket(online, touched, monkeypatch, name, words):
    monkeypatch.setenv(name, "made-up-other")
    assert refused() == f"The app cannot run online: {words}."
    assert touched == []


@aws_only
def test_a_table_with_other_keys_is_of_no_use(online, touched, monkeypatch):
    boto3.client("dynamodb").create_table(
        TableName="other-keys", BillingMode="PAY_PER_REQUEST", KeySchema=[{"AttributeName": "id", "KeyType": "HASH"}],
        AttributeDefinitions=[{"AttributeName": "id", "AttributeType": "S"}])
    monkeypatch.setenv("DOCQA_TABLE", "other-keys")
    assert "DOCQA_TABLE cannot be used (ValidationException)" in refused()


@aws_only
def test_it_names_everything_that_is_missing(online, touched, monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY")
    monkeypatch.setenv("DOCQA_TABLE", "made-up-other")
    monkeypatch.setenv("DOCQA_BUCKET", "made-up-other")
    words = refused()
    assert all(name in words for name in ("ANTHROPIC_API_KEY", "DOCQA_TABLE", "DOCQA_BUCKET"))


@aws_only
@pytest.mark.parametrize("error, code", [
    (ClientError({"Error": {"Code": "AccessDenied", "Message": NOT_ALLOWED}}, "Get"), "AccessDenied"),
    (EndpointConnectionError(endpoint_url=f"https://{BUCKET}.example"), "EndpointConnectionError")])
def test_the_words_of_aws_are_not_shown(online, touched, monkeypatch, error, code):
    """They can hold the number of the AWS account, and the log of a release is public."""
    def fails(**request):
        raise error
    monkeypatch.setattr(aws_client("s3"), "get_object", fails)
    monkeypatch.setattr(aws_client("dynamodb"), "get_item", fails)
    words = refused()
    assert words.count(f"({code})") == 2
    assert touched == []


@aws_only
def test_it_asks_aws_only_for_what_its_role_may_do(online, touched, monkeypatch):
    asked = []
    for service in ("s3", "dynamodb"):
        aws_client(service).meta.events.register(
            "before-call", lambda model, **more: asked.append(model.name), unique_id=f"test-{service}")
    try:
        with TestClient(app, base_url="https://testserver"):
            pass
    finally:
        for service in ("s3", "dynamodb"):
            aws_client(service).meta.events.unregister("before-call", unique_id=f"test-{service}")
    assert sorted(asked) == ["GetItem", "GetObject"]


def test_a_laptop_starts_without_any_setting(monkeypatch, nothing_of_this_computer):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    with TestClient(app) as http:
        body = http.get("/health").json()
    assert (body["status"], body["llm_configured"], body["version"]) == ("ok", False, None)
    assert config.REPO_ROOT == nothing_of_this_computer


def test_without_a_key_it_names_the_right_folder(monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    with pytest.raises(RuntimeError, match=r"backend/\.env"):
        config.get_api_key()


# --- /health ---------------------------------------------------------------------------------------

@pytest.mark.parametrize("value, version", [("0f3c9a", "0f3c9a"), ("", None)])
def test_health_says_which_version_runs(monkeypatch, value, version):
    monkeypatch.setenv("DOCQA_VERSION", value)
    assert TestClient(app).get("/health").json()["version"] == version


@aws_only
def test_health_asks_nobody(online, monkeypatch):
    """A failure elsewhere must not restart a healthy container."""
    monkeypatch.setattr(socket.socket, "connect", lambda *args: pytest.fail("It asked another computer."))
    for service in ("s3", "dynamodb"):
        monkeypatch.setattr(aws_client(service), "_make_api_call", lambda *args: pytest.fail("It asked AWS."))
    assert TestClient(app).get("/health").status_code == 200
