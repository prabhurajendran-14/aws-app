"""Build the replay file: the LLM findings recorded in evaluation run E (prompt v3, real API).

Usage:
    python scripts/build_replay.py

Writes data/replay/run_E.json. Replay mode (DOCQA_REPLAY) serves these findings instead of
calling the API, so demos show genuine model output at no cost.
"""
from __future__ import annotations

import json
from pathlib import Path

from docqa.skills.llm import LLM_SKILLS

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    documents = {}
    for split in ("dev", "test"):
        results = json.loads((ROOT / "eval" / "results" / f"run_E_{split}.json").read_text(encoding="utf-8"))
        for doc in results["documents"]:
            recorded = doc["findings"] + doc.get("dismissed", [])
            skills = {skill: [] for skill in LLM_SKILLS}
            for finding in recorded:
                if finding["skill"] in skills:
                    skills[finding["skill"]].append({k: v for k, v in finding.items() if k != "skill"})
            documents[f"{doc['doc_id']}.docx"] = {
                "split": split, "kind": doc["kind"], "cost_usd": doc["cost_usd"],
                "seconds": doc["seconds"], "skills": skills}
    out = ROOT / "data" / "replay" / "run_E.json"
    out.write_text(json.dumps({
        "source": "evaluation run E (prompt v3, confidence floor 0.2), real Claude Haiku 5.5 output",
        "note": "Findings the evidence check blocked are not recorded; replays cover the rest.",
        "documents": documents}, indent=1), encoding="utf-8")
    print(f"Wrote {out.relative_to(ROOT)} with {len(documents)} documents")


if __name__ == "__main__":
    main()
