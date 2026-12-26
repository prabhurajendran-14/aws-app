"""Check one .docx, accept every suggested fix and write the corrected copy.

For trying the corrected file in Word. The rule checks run, the AI checks do not, so it costs
nothing. The original is only read, and no other copy of it is kept.

Usage:
    python scripts/correct_one.py data/synthetic/dev/engagement_letter_19.docx corrected.docx
    python scripts/correct_one.py some.docx corrected.docx --type european --font arial_10
"""
from __future__ import annotations

import argparse
import tempfile
from collections.abc import Sequence
from datetime import UTC, datetime
from pathlib import Path
from typing import get_args

from docqa import storage
from docqa.config import Storage, load_settings
from docqa.models import CheckChoices, DocumentType, FontChoice
from docqa.review.models import DecisionRequest
from docqa.review.service import ReviewService
from docqa.review.stores import FolderOriginalStore, SqliteRunStore
from docqa.run_logging import check_and_log


def main(argv: Sequence[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Write a corrected copy of one Word document.")
    parser.add_argument("path", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--type", choices=get_args(DocumentType), default="us")
    parser.add_argument("--font", choices=get_args(FontChoice), default="calibri_11")
    args = parser.parse_args(argv)

    settings = load_settings()
    with tempfile.TemporaryDirectory() as folder:  # the database and the saved original go here
        settings.storage = Storage(log_dir=f"{folder}/logs", db_path=f"{folder}/docqa.db")
        report, log = check_and_log(args.path, settings, client=None,
                                    choices=CheckChoices(document_type=args.type, font=args.font))
        if report.error:
            raise SystemExit(report.error)
        conn = storage.connect(settings.storage.database())
        try:
            originals = FolderOriginalStore(settings.storage.uploads())
            originals.save(log.run_id, args.path.read_bytes())
            service = ReviewService(SqliteRunStore(conn), originals, now=lambda: datetime.now(UTC))
            fixes = [f for f in service.review(log.run_id).findings if "accept" in f.actions]
            if fixes:
                service.decide(log.run_id, DecisionRequest(
                    action="accept", finding_ids=[f.id for f in fixes], reviewer="correct_one.py"))
            result, corrected = service.corrected(log.run_id)
        finally:
            conn.close()

    for fix in fixes:
        # A font fix changes no words, so its sentence says more than the text before and after.
        change = f": {fix.suggested_fix}" if fix.after == fix.quote else f" -> {fix.after!r}"
        print(f"  paragraph {fix.paragraph_index:>2}  {fix.quote!r}{change}")
    print(f"Accepted {len(fixes)} fixes. Result: {result.result}, {len(result.undecided)} items without a decision.")
    for problem in result.problems:
        print(f"  {problem.check}: {problem.message}")
    if corrected is None:
        raise SystemExit("Nothing was written.")
    with open(args.output, "xb") as file:  # x: never overwrites a file
        file.write(corrected)
    print(f"Written to {args.output}")


if __name__ == "__main__":
    main()
