"""Load settings from config.yaml, the API key and the access code from the environment or .env, and the version
from the environment.

Keeping numbers like the model name and limits in a config file means you can
change them without editing code, and every run can log exactly what it used.
"""
from __future__ import annotations

import os
import tempfile
from pathlib import Path
from typing import Literal

import yaml
from dotenv import dotenv_values, load_dotenv
from pydantic import BaseModel, Field, SecretStr, model_validator

from docqa.models import HouseStyle

REPO_ROOT = Path(__file__).resolve().parents[2]  # src/docqa/config.py -> the folder backend/
CONFIG_PATH = REPO_ROOT / "config.yaml"
PROMPTS_DIR = REPO_ROOT / "prompts"


class LLMSettings(BaseModel):
    model: str = "claude-haiku-5-5"
    max_tokens: int = 2048
    max_tool_turns: int = 8
    max_paragraphs_per_fetch: int = 60
    timeout_seconds: float = 60
    schema_retries: int = 2
    api_retries: int = 3
    backoff_seconds: float = 1.0
    max_calls_per_document: int = 30
    max_seconds_per_document: float = 300
    input_price_per_mtok: float = 0.10
    output_price_per_mtok: float = 0.50

    @property
    def longest_document(self) -> int:
        """Most paragraphs one AI check can read. Its last turn is for the report."""
        return self.max_paragraphs_per_fetch * (self.max_tool_turns - 1)


class Limits(BaseModel):
    max_file_mb: float = 10
    max_unpacked_mb: float = 50  # a .docx is a zip file
    max_paragraphs: int = 2000
    # Online only, for everyone together (check_limits.py).
    max_checks_at_once: int = Field(default=2, ge=1)
    max_checks_per_day: int = Field(default=50, ge=1)
    # Only for visitors who take the tour without the access code (tours.py).
    max_tours_per_hour: int = Field(default=10, ge=1)  # for one visitor address
    max_tours_per_day: int = Field(default=200, ge=1)  # for everyone together, online only
    max_tour_requests_per_minute: int = Field(default=120, ge=1)  # for one tour
    max_tour_decisions: int = Field(default=200, ge=1)  # in one tour
    max_tour_characters: int = Field(default=500, ge=1)  # in typed wording


class Routing(BaseModel):
    confidence_threshold: float = 0.7
    discard_below: float = 0.2


class Tracing(BaseModel):
    enabled: bool = True
    capture_content: bool = False


class Storage(BaseModel):
    """Where the data is kept: a folder and SQLite on a laptop, or S3 and DynamoDB."""

    kind: Literal["local", "aws"] = "local"
    bucket: str = ""  # aws only: the S3 bucket for the files
    table: str = ""  # aws only: the DynamoDB table for the runs
    log_dir: str = "logs"
    db_path: str = "docqa.db"

    @model_validator(mode="after")
    def aws_needs_both_names(self) -> Storage:
        names = {"DOCQA_BUCKET": self.bucket, "DOCQA_TABLE": self.table}
        missing = [name for name, value in names.items() if not value]
        if self.kind == "aws" and missing:
            raise ValueError(f"DOCQA_STORAGE is aws, but {' and '.join(missing)} "
                             f"{'is' if len(missing) == 1 else 'are'} not set.")
        return self

    def log_path(self) -> Path:
        """Only on a laptop. With aws the log goes to the standard output."""
        return REPO_ROOT / self.log_dir / "runs.jsonl"

    def database(self) -> Path:
        return REPO_ROOT / self.db_path

    def uploads(self) -> Path:
        """The original files, next to the database that refers to them."""
        return self.database().parent / "uploads"

    def working(self) -> Path:
        """Where a document lies as a file while it is being checked. Online in the container's temporary folder."""
        if self.kind == "aws":
            return Path(tempfile.gettempdir()) / "docqa-checking"
        return self.database().parent / "checking"


# Environment variables that replace a value of Storage, e.g. to point tests at another database.
STORAGE_VARIABLES = {
    "kind": "DOCQA_STORAGE", "bucket": "DOCQA_BUCKET", "table": "DOCQA_TABLE",
    "db_path": "DOCQA_DB_PATH", "log_dir": "DOCQA_LOG_DIR",
}


class Settings(BaseModel):
    house_style: HouseStyle = HouseStyle()
    llm: LLMSettings = LLMSettings()
    limits: Limits = Limits()
    routing: Routing = Routing()
    storage: Storage = Storage()
    tracing: Tracing = Tracing()
    access_code: SecretStr | None = None  # only from DOCQA_ACCESS_CODE, because config.yaml is public
    version: str | None = None  # the Git commit of the image, from DOCQA_VERSION. None on a laptop
    prompt_versions: dict[str, str] = {
        "defined_terms": "v3",
        "cross_references": "v3",
        "party_names": "v3",
    }


def load_settings(path: Path | None = None) -> Settings:
    path = path or CONFIG_PATH
    with open(path, encoding="utf-8") as f:
        data = yaml.safe_load(f) or {}
    if "access_code" in data:
        raise ValueError(f"{path.name} has an access_code. Set DOCQA_ACCESS_CODE instead, and choose a new code.")
    settings = Settings.model_validate(data)
    from_environment = {field: os.environ[name] for field, name in STORAGE_VARIABLES.items() if name in os.environ}
    settings.storage = Storage.model_validate(settings.storage.model_dump() | from_environment)
    code = os.environ.get("DOCQA_ACCESS_CODE", dotenv_values(REPO_ROOT / ".env").get("DOCQA_ACCESS_CODE"))
    settings.access_code = SecretStr(code.strip()) if code and code.strip() else None
    settings.version = os.environ.get("DOCQA_VERSION") or None
    return settings


def load_prompt(skill: str, version: str) -> str:
    path = PROMPTS_DIR / f"{skill}_{version}.md"
    return path.read_text(encoding="utf-8")


def get_api_key() -> str:
    load_dotenv(REPO_ROOT / ".env")
    key = os.environ.get("ANTHROPIC_API_KEY", "").strip()
    if not key:
        raise RuntimeError("ANTHROPIC_API_KEY is not set. Add it to backend/.env, or set it in the environment.")
    return key
