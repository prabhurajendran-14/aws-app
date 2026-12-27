"""Shared test helpers. pytest loads conftest.py automatically."""
import boto3
import pytest
from api_setup import LLM, Api
from docx import Document
from docx.shared import Pt
from moto import mock_aws

from docqa import config
from docqa.api import app, get_client, get_settings
from docqa.api_access import use_access_code
from docqa.config import Storage
from docqa.llm_client import FakeBackend, LLMClient
from docqa.parser import parse_docx

BUCKET, TABLE = "docqa-test-files", "docqa-test-runs"


@pytest.fixture(autouse=True)
def no_real_aws(monkeypatch):
    """No test can use a real AWS login, or the storage that is set on this computer."""
    for name in ("AWS_ACCESS_KEY_ID", "AWS_SECRET_ACCESS_KEY", "AWS_SESSION_TOKEN"):
        monkeypatch.setenv(name, "testing")
    monkeypatch.setenv("AWS_DEFAULT_REGION", "eu-west-2")
    monkeypatch.setenv("AWS_CONFIG_FILE", "/dev/null")
    monkeypatch.setenv("AWS_SHARED_CREDENTIALS_FILE", "/dev/null")
    monkeypatch.setenv("AWS_EC2_METADATA_DISABLED", "true")
    for name in ("AWS_PROFILE", "DOCQA_STORAGE", "DOCQA_BUCKET", "DOCQA_TABLE"):
        monkeypatch.delenv(name, raising=False)


@pytest.fixture(autouse=True)
def nothing_of_this_computer(monkeypatch, tmp_path_factory):
    """The app deletes documents, so no test can reach the real database, uploads, logs or .env, not even by
    forgetting to say where its own are. Temporary files get a folder of their own, so that a test can look into it."""
    folder = tmp_path_factory.mktemp("app")
    monkeypatch.setattr(config, "REPO_ROOT", folder)
    monkeypatch.setattr("tempfile.tempdir", str(tmp_path_factory.mktemp("tmp")))
    for name in ("DOCQA_DB_PATH", "DOCQA_LOG_DIR", "DOCQA_ACCESS_CODE", "DOCQA_VERSION"):
        monkeypatch.delenv(name, raising=False)
    use_access_code(app, config.Settings())  # the start of the app does this, and most tests do not start it
    get_settings.cache_clear()
    yield folder
    get_settings.cache_clear()


@pytest.fixture(params=["local", "aws"])
def storage_settings(request, tmp_path):
    """Both versions of the storage, empty. On AWS it is moto, which answers inside this process.

    For a test about one version only: @pytest.mark.parametrize("storage_settings", ["local"], indirect=True)
    """
    folders = {"log_dir": str(tmp_path / "logs"), "db_path": str(tmp_path / "test.db")}
    if request.param == "local":
        yield Storage(**folders)
        return
    with mock_aws():
        boto3.client("s3").create_bucket(
            Bucket=BUCKET, CreateBucketConfiguration={"LocationConstraint": "eu-west-2"})
        boto3.client("dynamodb").create_table(
            TableName=TABLE, BillingMode="PAY_PER_REQUEST",
            KeySchema=[{"AttributeName": "run_id", "KeyType": "HASH"}, {"AttributeName": "part", "KeyType": "RANGE"}],
            AttributeDefinitions=[{"AttributeName": name, "AttributeType": "S"} for name in ("run_id", "part")])
        yield Storage(**folders, kind="aws", bucket=BUCKET, table=TABLE)


@pytest.fixture
def api(tmp_path, storage_settings):
    made = Api(tmp_path, storage_settings)
    app.dependency_overrides[get_settings] = lambda: made.settings
    app.dependency_overrides[get_client] = lambda: LLMClient(
        backend=FakeBackend(made.replies), settings=LLM, sleep=lambda s: None)
    yield made
    app.dependency_overrides.clear()


@pytest.fixture
def new_doc():
    """A blank python-docx document already set to the house style (Calibri 11)."""
    document = Document()
    document.styles["Normal"].font.name = "Calibri"
    document.styles["Normal"].font.size = Pt(11)
    return document


@pytest.fixture
def parse(tmp_path):
    """Save a python-docx document to a temp file and parse it with our parser."""
    def _parse(document):
        path = tmp_path / "sample.docx"
        document.save(path)
        return parse_docx(path)
    return _parse
