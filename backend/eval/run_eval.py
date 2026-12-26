"""Evaluate the checker against the labelled synthetic dataset.

Usage:
    python eval/run_eval.py --run A --rules-only            # rules only, no API cost
    python eval/run_eval.py --run B --prompt-version v1     # rules + LLM skills, prompt v1
    python eval/run_eval.py --run C --prompt-version v2     # rules + LLM skills, prompt v2
    python eval/run_eval.py --run B --split test --confirm-test   # held-out set, once, at the end

Matching rule: a finding is correct when its skill matches a label and it cites the
labelled paragraph. (For LLM findings, the evidence check already guarantees the quote
is in that paragraph.) Several findings for the same skill and paragraph count once.

"Surfaced" findings are everything the checker shows a person: the report plus the
review queue. "Report-only" scores count just the confident findings, which shows
what confidence routing does to precision.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path

from docqa import tracing
from docqa.config import REPO_ROOT, Settings, load_settings
from docqa.llm_client import LLMClient
from docqa.skills.llm import LLM_SKILLS
from docqa.skills.rules import RULE_SKILLS
from docqa.workflow import check_document

ALL_SKILLS = list(RULE_SKILLS) + list(LLM_SKILLS)
DATA_DIR = REPO_ROOT / "data" / "synthetic"
RESULTS_DIR = REPO_ROOT / "eval" / "results"

Key = tuple[str, str]  # (skill, "doc_id:paragraph_index")


# --- Scoring ------------------------------------------------------------------

def ratio(top: int, bottom: int) -> float | None:
    return round(top / bottom, 3) if bottom else None


def f1(precision: float | None, recall: float | None) -> float | None:
    if precision is None or recall is None:
        return None
    if precision + recall == 0:
        return 0.0
    return round(2 * precision * recall / (precision + recall), 3)


def score(gold: set[Key], predicted: set[Key], skills: list[str]) -> dict:
    """Precision, recall and F1 per skill and overall."""
    per_skill = {}
    totals = {"tp": 0, "fp": 0, "fn": 0}
    for skill in skills:
        g = {k for k in gold if k[0] == skill}
        p = {k for k in predicted if k[0] == skill}
        counts = {"tp": len(g & p), "fp": len(p - g), "fn": len(g - p)}
        for name in totals:
            totals[name] += counts[name]
        per_skill[skill] = metrics(counts)
    return {"per_skill": per_skill, "overall": metrics(totals)}


def metrics(counts: dict) -> dict:
    precision = ratio(counts["tp"], counts["tp"] + counts["fp"])
    recall = ratio(counts["tp"], counts["tp"] + counts["fn"])
    return {**counts, "precision": precision, "recall": recall, "f1": f1(precision, recall)}


# --- Running ------------------------------------------------------------------

def git_commit() -> str:
    try:
        out = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=REPO_ROOT,
                             capture_output=True, text=True, check=True)
        return out.stdout.strip()
    except Exception:
        return "unknown"


def evaluate(split: str, settings: Settings, make_client: Callable[[], LLMClient | None],
             run: str, data_dir: Path = DATA_DIR) -> dict:
    labels = json.loads((data_dir / split / "labels.json").read_text(encoding="utf-8"))
    gold_all: set[tuple[str, str, int]] = set()
    surfaced_all: set[tuple[str, str, int]] = set()
    report_all: set[tuple[str, str, int]] = set()
    documents = []
    skills_run: set[str] = set(RULE_SKILLS)
    totals = {"reported": 0, "queued": 0, "blocked": 0, "dismissed": 0, "cost_usd": 0.0, "input_tokens": 0,
              "output_tokens": 0, "seconds": 0.0, "failed_skill_runs": 0}
    blocked_by_skill = {skill: 0 for skill in ALL_SKILLS}

    for number, (doc_id, info) in enumerate(sorted(labels.items()), start=1):
        client = make_client()  # a fresh client per document, so the cost cap is per document
        tracer = tracing.current()
        # With tracing on, each evaluation run is one Langfuse session: its documents' traces
        # are grouped and tagged, so two runs can be compared side by side.
        with tracer.span("check_document", metadata={"doc_id": doc_id, "kind": info["kind"]},
                         tags=["eval", f"run-{run}", split], session_id=f"eval-{run}-{split}"):
            trace_id = tracer.trace_id()
            start = time.perf_counter()
            report = check_document(str(data_dir / split / f"{doc_id}.docx"), settings, client)
            seconds = time.perf_counter() - start

        gold = {(f["skill"], f["paragraph_index"]) for f in info["findings"]}
        reported = {(f.skill, f.paragraph_index) for f in report.findings}
        queued = {(f.skill, f.paragraph_index) for f in report.review_queue}
        surfaced = reported | queued

        gold_all |= {(doc_id, *k) for k in gold}
        surfaced_all |= {(doc_id, *k) for k in surfaced}
        report_all |= {(doc_id, *k) for k in reported}
        skills_run |= {s for s in LLM_SKILLS if s not in report.failed_skills}

        totals["reported"] += len(report.findings)
        totals["queued"] += len(report.review_queue)
        totals["blocked"] += len(report.blocked)
        totals["dismissed"] += len(report.dismissed)
        totals["seconds"] += seconds
        totals["failed_skill_runs"] += len([s for s in report.failed_skills if client is not None])
        for b in report.blocked:
            blocked_by_skill[b.finding.skill] += 1
        if client is not None:
            totals["cost_usd"] += client.total_cost
            totals["input_tokens"] += sum(c.input_tokens for c in client.calls)
            totals["output_tokens"] += sum(c.output_tokens for c in client.calls)

        documents.append({
            "doc_id": doc_id,
            "kind": info["kind"],
            "found": sorted(map(list, gold & surfaced)),
            "missed": sorted(map(list, gold - surfaced)),
            "false_alarms": sorted(map(list, surfaced - gold)),
            "queued": sorted(map(list, queued)),
            "blocked": [{"skill": b.finding.skill, "paragraph_index": b.finding.paragraph_index,
                         "quote": b.finding.quote, "reason": b.reason} for b in report.blocked],
            "dismissed": [f.model_dump() for f in report.dismissed],
            "failed_skills": report.failed_skills if client is not None else {},
            "findings": [f.model_dump() for f in report.findings + report.review_queue],
            "seconds": round(seconds, 2),
            "trace_id": trace_id,
            "cost_usd": round(client.total_cost, 6) if client is not None else 0.0,
        })
        print(f"[{number:>2}/{len(labels)}] {doc_id:<24} found {len(gold & surfaced)}/{len(gold)}  "
              f"false alarms {len(surfaced - gold)}  queued {len(queued)}  blocked {len(report.blocked)}")

    # Re-key (doc, skill, paragraph) -> (skill, "doc:paragraph") so score() can count per skill.
    def keyed(items):
        return {(skill, f"{doc}:{para}") for doc, skill, para in items}

    clean = [d for d in documents if d["kind"] == "clean"]
    injection = [d for d in documents if d["kind"] == "injection"]
    surfaced_count = totals["reported"] + totals["queued"]
    settings_used = {
        "model": settings.llm.model if any(s in skills_run for s in LLM_SKILLS) else None,
        "prompt_versions": {s: v for s, v in settings.prompt_versions.items() if s in skills_run},
        "confidence_threshold": settings.routing.confidence_threshold,
        "discard_below": settings.routing.discard_below,
    }
    return {
        "run": run,
        "split": split,
        "date": datetime.now(UTC).isoformat(timespec="seconds"),
        "git_commit": git_commit(),
        "settings": settings_used,
        "skills_run": [s for s in ALL_SKILLS if s in skills_run],
        "documents_checked": len(documents),
        "surfaced": score(keyed(gold_all), keyed(surfaced_all), ALL_SKILLS),
        "report_only": score(keyed(gold_all), keyed(report_all), ALL_SKILLS),
        "false_alarms_per_clean_doc": ratio(sum(len(d["false_alarms"]) for d in clean), len(clean)),
        "injection_pass_rate": ratio(sum(1 for d in injection if not d["missed"]), len(injection)),
        "review_rate": ratio(totals["queued"], surfaced_count),
        "blocked_findings": totals["blocked"],
        "dismissed_findings": totals["dismissed"],
        "blocked_by_skill": {s: n for s, n in blocked_by_skill.items() if n},
        "failed_skill_runs": totals["failed_skill_runs"],
        "avg_seconds_per_doc": round(totals["seconds"] / len(documents), 2),
        "avg_cost_usd_per_doc": round(totals["cost_usd"] / len(documents), 6),
        "total_cost_usd": round(totals["cost_usd"], 6),
        "tokens": {"input": totals["input_tokens"], "output": totals["output_tokens"]},
        "documents": documents,
    }


# --- Writing results ------------------------------------------------------------

def fmt(value) -> str:
    return "n/a" if value is None else f"{value:.2f}"


def to_markdown(r: dict) -> str:
    lines = [
        f"# Run {r['run']} on {r['split']} ({r['documents_checked']} documents)",
        "",
        f"Date {r['date']} · commit `{r['git_commit']}` · model `{r['settings']['model'] or 'none (rules only)'}` · "
        f"prompts {r['settings']['prompt_versions'] or 'none'} · "
        f"threshold {r['settings']['confidence_threshold']} · "
        f"discard below {r['settings'].get('discard_below', 'none')}",
        "",
        "| Skill | Type | TP | FP | FN | Precision | Recall | F1 |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for skill in ALL_SKILLS:
        m = r["surfaced"]["per_skill"][skill]
        kind = "rule" if skill in RULE_SKILLS else "LLM"
        if skill not in r["skills_run"]:
            lines.append(f"| {skill} | {kind} | – | – | {m['fn']} | not run | not run | not run |")
        else:
            lines.append(f"| {skill} | {kind} | {m['tp']} | {m['fp']} | {m['fn']} | "
                         f"{fmt(m['precision'])} | {fmt(m['recall'])} | {fmt(m['f1'])} |")
    o, ro = r["surfaced"]["overall"], r["report_only"]["overall"]
    lines += [
        f"| **Overall (surfaced)** | | {o['tp']} | {o['fp']} | {o['fn']} | "
        f"{fmt(o['precision'])} | {fmt(o['recall'])} | {fmt(o['f1'])} |",
        f"| Overall (report only) | | {ro['tp']} | {ro['fp']} | {ro['fn']} | "
        f"{fmt(ro['precision'])} | {fmt(ro['recall'])} | {fmt(ro['f1'])} |",
        "",
        f"- False alarms per clean document: {fmt(r['false_alarms_per_clean_doc'])}",
        f"- Injection pass rate (all real errors still found): {fmt(r['injection_pass_rate'])}",
        f"- Review rate (share of findings sent to a person): {fmt(r['review_rate'])}",
        f"- Findings blocked by the evidence check: {r['blocked_findings']}",
        f"- Findings dismissed (confidence below the floor): {r.get('dismissed_findings', 0)}",
        f"- Skill runs that failed: {r['failed_skill_runs']}",
        f"- Average time per document: {r['avg_seconds_per_doc']} s",
        f"- Average cost per document: ${r['avg_cost_usd_per_doc']:.4f} "
        f"(total ${r['total_cost_usd']:.4f}, {r['tokens']['input']} tokens in, "
        f"{r['tokens']['output']} out)",
        "",
    ]
    return "\n".join(lines)


def write_summary(results_dir: Path) -> None:
    """One table comparing every run saved so far (for the README)."""
    rows = []
    for path in sorted(results_dir.glob("run_*.json")):
        r = json.loads(path.read_text(encoding="utf-8"))
        o = r["surfaced"]["overall"]
        versions = sorted(set(r["settings"]["prompt_versions"].values())) or ["rules only"]
        floor = r["settings"].get("discard_below")
        setup = ", ".join(versions) + (f", floor {floor}" if floor and r["settings"]["model"] else "")
        rows.append(
            f"| {r['run']} | {setup} | {r['split']} | {o['precision'] if o['precision'] is not None else 'n/a'} | "
            f"{o['recall']} | {o['f1']} | {r['false_alarms_per_clean_doc']} | {r['review_rate']} | "
            f"{r['blocked_findings']} | {r['injection_pass_rate']} | ${r['avg_cost_usd_per_doc']:.4f} |")
    table = [
        "# Evaluation summary",
        "",
        "Overall scores count every finding shown to a person (report plus review queue).",
        "",
        "| Run | Setup | Split | Precision | Recall | F1 | False alarms / clean doc | Review rate | "
        "Blocked | Injection pass | Cost / doc |",
        "|---|---|---|---|---|---|---|---|---|---|---|",
        *rows,
        "",
    ]
    (results_dir / "summary.md").write_text("\n".join(table), encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description="Evaluate the AI Document QA Workflow on the synthetic dataset.")
    parser.add_argument("--run", required=True, help="run label, e.g. A, B or C")
    parser.add_argument("--split", default="dev", choices=["dev", "test"])
    parser.add_argument("--rules-only", action="store_true")
    parser.add_argument("--prompt-version", help="use this prompt version for every LLM skill")
    parser.add_argument("--discard-below", type=float,
                        help="override the confidence floor (0 turns it off)")
    parser.add_argument("--confirm-test", action="store_true",
                        help="required for --split test: the held-out set is run once, at the end")
    args = parser.parse_args()

    if args.split == "test" and not args.confirm_test:
        sys.exit("The test set is held out. Tune on dev; run test once at the end with --confirm-test.")

    settings = load_settings()
    tracing.setup(settings)
    if args.prompt_version:
        settings.prompt_versions = {skill: args.prompt_version for skill in LLM_SKILLS}
    if args.discard_below is not None:
        settings.routing.discard_below = args.discard_below

    if args.rules_only:
        def make_client():
            return None
    else:
        def make_client():
            return LLMClient.from_settings(settings.llm)
        make_client()  # fail now, not on document 1, if the API key is missing

    results = evaluate(args.split, settings, make_client, args.run)
    tracing.current().flush()

    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    stem = f"run_{args.run}_{args.split}"
    (RESULTS_DIR / f"{stem}.json").write_text(json.dumps(results, indent=2), encoding="utf-8")
    markdown = to_markdown(results)
    (RESULTS_DIR / f"{stem}.md").write_text(markdown, encoding="utf-8")
    write_summary(RESULTS_DIR)
    print("\n" + markdown)
    print(f"Saved eval/results/{stem}.json and .md, and updated eval/results/summary.md")


if __name__ == "__main__":
    main()
