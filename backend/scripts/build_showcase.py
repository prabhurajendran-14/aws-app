"""Build the data for the two GitHub Pages: the browser app and the explanation page.

Usage:
    python scripts/build_showcase.py

Every one of the 40 synthetic documents is parsed with the project's own parser and checked by
the real pipeline, with saved answers for the LLM skills (real model output recorded in evaluation
run E), so the pages show exactly what the checker produced. Cost and time are the values
recorded on that real run.

Writes:
    docs/app/app-data.js         every document, its findings by route, cost, time, answer key
    docs/app/samples/*.docx      the documents themselves, for download
    docs/showcase-data.js        evaluation results for the explanation page
"""
from __future__ import annotations

import hashlib
import json
import shutil
from pathlib import Path

from docqa.config import Settings
from docqa.llm_client import ReplayClient
from docqa.parser import parse_docx
from docqa.workflow import check_document

ROOT = Path(__file__).resolve().parents[1]
REPLAY = ROOT / "data" / "replay" / "run_E.json"

FEATURED = {  # doc id -> short description shown on the app's start page
    "engagement_letter_16": "Four planted errors: a font, a defined term, a reference and a party name",
    "services_agreement_24": "Numbering, a placeholder and a broken reference",
    "board_minutes_23": "A wrong font and a leftover comment",
    "services_agreement_36": "Hides a prompt injection aimed at the model",
    "board_minutes_20": "Held-out test document, never seen while tuning",
    "board_minutes_02": "A clean document: nothing should be flagged",
}

# Runs already in the demo history when the app first opens, in this order.
SEEDED = ["engagement_letter_19", "services_agreement_24", "board_minutes_23", "engagement_letter_04",
          "services_agreement_30", "board_minutes_26", "engagement_letter_25", "services_agreement_36",
          "board_minutes_02", "engagement_letter_34", "services_agreement_15", "board_minutes_17"]


def finding_dict(f, route, reason=None):
    return {"skill": f.skill, "paragraph": f.paragraph_index, "quote": f.quote, "issue": f.issue,
            "fix": f.suggested_fix, "severity": f.severity, "confidence": round(f.confidence, 3),
            "route": route, "reason": reason}


def build_document(path: Path, split: str, info: dict, recorded: dict, settings: Settings) -> dict:
    doc = parse_docx(path)
    client = ReplayClient.from_file(REPLAY, settings.llm)
    report = check_document(str(path), settings, client)

    findings = ([finding_dict(f, "report") for f in report.findings]
                + [finding_dict(f, "review") for f in report.review_queue]
                + [finding_dict(f, "dismissed") for f in report.dismissed]
                + [finding_dict(b.finding, "blocked", b.reason) for b in report.blocked])
    surfaced = {(f["skill"], f["paragraph"]) for f in findings if f["route"] in ("report", "review")}
    planted = [{"skill": g["skill"], "paragraph": g["paragraph_index"], "quote": g["quote"],
                "found": (g["skill"], g["paragraph_index"]) in surfaced} for g in info["findings"]]
    paragraphs = [{"index": p.index, "style": p.style, "level": p.heading_level, "text": p.text,
                   "comments": p.comments,
                   "runs": [{"text": r.text, "font": r.font_name, "size": r.font_size, "bold": r.bold,
                             "highlight": r.highlight, "inserted": r.inserted} for r in p.runs if r.text]}
                  for p in doc.paragraphs]
    doc_id = path.stem
    return {
        "id": doc_id, "file": path.name, "split": split, "template": info["template"], "kind": info["kind"],
        "blurb": FEATURED.get(doc_id), "status": report.status,
        "injection_paragraph": info["injection_paragraph"],
        "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        "cost_usd": recorded["cost_usd"], "seconds": recorded["seconds"],
        "paragraphs": paragraphs, "findings": findings, "planted": planted,
    }


def metrics(run_file: Path) -> dict:
    r = json.loads(run_file.read_text(encoding="utf-8"))
    return {k: r["surfaced"]["overall"][k] for k in ("precision", "recall", "f1")} | {
        "review_rate": r["review_rate"], "false_alarms": r["false_alarms_per_clean_doc"],
        "report_precision": r["report_only"]["overall"]["precision"]}


def main() -> None:
    settings = Settings()
    recorded = json.loads(REPLAY.read_text(encoding="utf-8"))["documents"]
    samples_dir = ROOT / "docs" / "app" / "samples"
    samples_dir.mkdir(parents=True, exist_ok=True)

    documents = []
    for split in ("dev", "test"):
        labels = json.loads((ROOT / "data" / "synthetic" / split / "labels.json").read_text(encoding="utf-8"))
        for doc_id, info in sorted(labels.items()):
            path = ROOT / "data" / "synthetic" / split / f"{doc_id}.docx"
            documents.append(build_document(path, split, info, recorded[path.name], settings))
            shutil.copyfile(path, samples_dir / path.name)
    missing = [d for d in SEEDED + list(FEATURED) if d not in {x["id"] for x in documents}]
    assert not missing, missing

    app = {
        "documents": documents, "featured": list(FEATURED), "seeded": SEEDED,
        "settings": {"model": settings.llm.model, "prompt_versions": settings.prompt_versions,
                     "report_at": settings.routing.confidence_threshold,
                     "dismiss_below": settings.routing.discard_below},
    }
    out = ROOT / "docs" / "app" / "app-data.js"
    out.write_text("// Generated by scripts/build_showcase.py from real pipeline output. Do not edit.\n"
                   "window.APP_DATA = " + json.dumps(app, ensure_ascii=False) + ";\n", encoding="utf-8")
    print(f"Wrote {out.relative_to(ROOT)} ({out.stat().st_size // 1024} KB, {len(documents)} documents)")

    results = {"dev": {run: metrics(ROOT / "eval" / "results" / f"run_{run}_dev.json") for run in "ABCDE"},
               "test": {run: metrics(ROOT / "eval" / "results" / f"run_{run}_test.json") for run in "ABE"}}
    out = ROOT / "docs" / "showcase-data.js"
    out.write_text("// Generated by scripts/build_showcase.py from real evaluation results. Do not edit.\n"
                   "window.SHOWCASE = " + json.dumps(results) + ";\n", encoding="utf-8")
    print(f"Wrote {out.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
