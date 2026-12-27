"""Check one .docx from the command line and print the report, tokens and cost.

Usage:
    python scripts/check_one.py data/synthetic/dev/engagement_letter_19.docx
    python scripts/check_one.py some.docx --rules-only     # no API calls, no cost
"""
from __future__ import annotations

import argparse

from docqa import tracing
from docqa.config import load_settings
from docqa.llm_client import LLMClient
from docqa.run_logging import check_and_log


def main() -> None:
    parser = argparse.ArgumentParser(description="Check one Word document.")
    parser.add_argument("path")
    parser.add_argument("--rules-only", action="store_true", help="skip the LLM skills")
    parser.add_argument("--no-log", action="store_true", help="do not write the run log")
    args = parser.parse_args()

    settings = load_settings()
    tracer = tracing.setup(settings)
    client = None
    if not args.rules_only:
        try:
            client = LLMClient.from_settings(settings.llm)
        except RuntimeError as error:  # no API key
            print(f"{error}\nRunning rules only.\n")

    report, log = check_and_log(args.path, settings, client, write=not args.no_log)

    print(f"Run ID:   {log.run_id}  ({log.latency_seconds:.1f} s)")
    print(f"Document: {report.document}")
    print(f"Status:   {report.status}{'  (PARTIAL)' if report.partial else ''}")
    if report.error:
        print(f"Error:    {report.error}")
        return

    def show(title, findings):
        print(f"\n{title} ({len(findings)})")
        for f in findings:
            print(f"  [{f.paragraph_index:>2}] {f.skill:<17} conf {f.confidence:.2f}  {f.quote!r}")
            print(f"       {f.issue}")

    show("Report", report.findings)
    show("Review queue", report.review_queue)

    print(f"\nBlocked by evidence check ({len(report.blocked)})")
    for b in report.blocked:
        print(f"  {b.finding.skill}: {b.finding.quote!r} - {b.reason}")

    print(f"Dismissed as not an issue (confidence below the floor): {len(report.dismissed)}")

    if report.failed_skills:
        print("\nSkills that did not run")
        for skill, reason in report.failed_skills.items():
            print(f"  {skill}: {reason}")

    if client is not None:
        tokens_in = sum(c.input_tokens for c in client.calls)
        tokens_out = sum(c.output_tokens for c in client.calls)
        print(f"\nModel: {settings.llm.model}")
        print(f"Calls: {len(client.calls)} ok, {len(client.errors)} retried errors")
        print(f"Tokens: {tokens_in} in, {tokens_out} out")
        print(f"Estimated cost: ${client.total_cost:.5f}")
    if not args.no_log:
        kept = settings.storage
        print(f"\nLogged to {kept.log_path()} and {kept.database()}" if kept.kind == "local" else
              f"\nLogged to the output above and the table {kept.table}")
    if log.trace_url:
        print(f"Langfuse trace: {log.trace_url}")
    tracer.flush()  # send any buffered spans before the script exits


if __name__ == "__main__":
    main()
