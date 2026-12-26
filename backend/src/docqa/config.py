"""Load settings from config.yaml and the API key from .env.

Keeping numbers like the model name and limits in a config file means you can
change them without editing code, and every run can log exactly what it used.
"""
from __future__ import annotations

import os
from pathlib import Path

import yaml
from dotenv import load_dotenv
from pydantic import BaseModel

from docqa.models import HouseStyle

REPO_ROOT = Path(__file__).resolve().parents[2]  # src/docqa/config.py -> repo root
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
    input_price_per_mtok: float = 0.10
    output_price_per_mtok: float = 0.50


class Limits(BaseModel):
    max_file_mb: float = 10
    max_paragraphs: int = 2000


class Routing(BaseModel):
    confidence_threshold: float = 0.7
    discard_below: float = 0.2


class Tracing(BaseModel):
    enabled: bool = True
    capture_content: bool = False


class Storage(BaseModel):
    log_dir: str = "logs"
    db_path: str = "docqa.db"

    def log_path(self) -> Path:
        return REPO_ROOT / self.log_dir / "runs.jsonl"

    def database(self) -> Path:
        return REPO_ROOT / self.db_path

    def uploads(self) -> Path:
        """The original files, next to the database that refers to them."""
        return self.database().parent / "uploads"


class Demo(BaseModel):
    replay_file: str | None = None      # recorded LLM findings to replay instead of calling the API
    replay_delay_seconds: float | None = None  # pause per skill; None = each document's recorded time


class Settings(BaseModel):
    house_style: HouseStyle = HouseStyle()
    llm: LLMSettings = LLMSettings()
    limits: Limits = Limits()
    routing: Routing = Routing()
    storage: Storage = Storage()
    tracing: Tracing = Tracing()
    demo: Demo = Demo()
    prompt_versions: dict[str, str] = {
        "defined_terms": "v3",
        "cross_references": "v3",
        "party_names": "v3",
    }


def load_settings(path: Path | None = None) -> Settings:
    path = path or CONFIG_PATH
    with open(path, encoding="utf-8") as f:
        data = yaml.safe_load(f) or {}
    settings = Settings.model_validate(data)
    # Environment variables override storage paths, e.g. to point tests or a demo at another database.
    settings.storage.db_path = os.environ.get("DOCQA_DB_PATH", settings.storage.db_path)
    settings.storage.log_dir = os.environ.get("DOCQA_LOG_DIR", settings.storage.log_dir)
    settings.demo.replay_file = os.environ.get("DOCQA_REPLAY", settings.demo.replay_file)
    if os.environ.get("DOCQA_REPLAY_DELAY"):
        settings.demo.replay_delay_seconds = float(os.environ["DOCQA_REPLAY_DELAY"])
    return settings


def load_prompt(skill: str, version: str) -> str:
    path = PROMPTS_DIR / f"{skill}_{version}.md"
    return path.read_text(encoding="utf-8")


def get_api_key() -> str:
    load_dotenv(REPO_ROOT / ".env")
    key = os.environ.get("ANTHROPIC_API_KEY", "").strip()
    if not key:
        raise RuntimeError("ANTHROPIC_API_KEY is not set. Add it to the .env file in the repo root.")
    return key
