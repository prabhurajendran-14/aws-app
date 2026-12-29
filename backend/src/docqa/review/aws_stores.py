"""The storage on AWS: files in S3, and runs and decisions in one DynamoDB table.

The table has the partition key run_id and the sort key part. Each record of a run is one part:

  RUN                   status, times, choices and the run log without the file name
  FACTS#001...          per finding: number, check, route, severity, confidence, paragraph number
  DECISION#00001...     one decision, without typed text
  TEXT#NAME             the file name
  TEXT#FINDINGS#001...  per finding: everything that is, or could quote, text of the document
  TEXT#DECISION#00001...  the typed text of one decision

Everything that holds document text begins with TEXT# and is kept for a day, the rest for 30 days.
The app deletes the text itself (review/deletion.py). expires_at is for AWS's own deletion, which can be days late.

One more partition, TO-DELETE, has a record for each run that still has text: part is the run ID, and due the time to
delete it. It never expires, because AWS would then forget a file that could not be deleted.

The partition CHECKS-PER-DAY has a record for each day: part is the date in UTC, and checks how many have begun.
TOURS-PER-DAY has the same, with tours, for the tours that began without the access code.

Findings are compressed and cut into pieces, because one record holds at most 400 KB.
"""
from __future__ import annotations

import gzip
import json
import logging
import uuid
from collections.abc import Callable
from datetime import UTC, datetime
from functools import lru_cache
from time import sleep
from typing import TYPE_CHECKING, Any

import boto3
from boto3.dynamodb.types import TypeDeserializer, TypeSerializer
from botocore.config import Config
from botocore.exceptions import BotoCoreError, ClientError

from docqa.models import CheckChoices, RunLog
from docqa.review.models import HistoryEntry, RunRecord, StoredFinding
from docqa.review.report import in_document_order, refused_log, status_after, stored_findings
from docqa.review.state import RUN_KEPT, TEXT_KEPT, DocumentDeleted, due_at, moment
from docqa.review.stores import HistoryChanged, file_name, is_run_id

if TYPE_CHECKING:
    from docqa.workflow import Report

TO_DELETE, CHECKS_PER_DAY, TOURS_PER_DAY = "TO-DELETE", "CHECKS-PER-DAY", "TOURS-PER-DAY"
MARK_TRIES = 5  # when something else changes the run at the same moment
PIECE = 300_000  # bytes
# One transaction holds at most 4 MB and 100 steps. The margin is for what AWS counts and we cannot see.
MOST_BYTES, MOST_STEPS = 3_500_000, 100
TOO_MUCH_TEXT = "This document has too much text for this app. Split it and check each part."
FACTS = {"id", "route", "skill", "severity", "confidence", "paragraph_index"}
LIMITS = Config(connect_timeout=5, read_timeout=10, retries={"total_max_attempts": 3, "mode": "standard"})


@lru_cache
def aws_client(service: str) -> Any:
    """One client per service for the whole app: it is slow to make, and threads can share it."""
    # At level DEBUG, botocore logs whole requests and answers, so also document text.
    logging.getLogger("botocore").setLevel(logging.INFO)
    return boto3.Session().client(service, config=LIMITS)


def storage_problems(bucket: str, table: str) -> list[str]:
    """Looks for a file and a record that do not exist, which changes nothing. This finds a wrong name, wrong keys,
    no network and a role that may not read. It does not find a role that may not write."""
    nobody = str(uuid.uuid4())
    looks = {
        "the table in DOCQA_TABLE": lambda: DynamoRunStore(aws_client("dynamodb"), table).run(nobody),
        "the bucket in DOCQA_BUCKET": lambda: S3OriginalStore(aws_client("s3"), bucket).read(nobody)}
    return [f"{name} cannot be used ({reason})" for name, look in looks.items() if (reason := why_not(look))]


def why_not(look: Callable[[], Any]) -> str | None:
    """Only the kind of error. The words of AWS can hold the number of the account."""
    try:
        look()
    except ClientError as error:
        return error.response["Error"]["Code"]
    except BotoCoreError as error:  # no answer, no sign-in or no region
        return type(error).__name__
    return None


class S3OriginalStore:
    def __init__(self, client: Any, bucket: str) -> None:
        self.client = client
        self.bucket = bucket

    def save(self, run_id: str, data: bytes) -> None:
        try:
            self.client.put_object(Bucket=self.bucket, Key=file_name(run_id), Body=data, IfNoneMatch="*")
        except ClientError as error:
            if error.response["Error"]["Code"] != "PreconditionFailed":
                raise
            # The same bytes: an earlier try did save them, and only the answer of S3 was lost.
            if self.read(run_id) != data:
                raise FileExistsError(f"Run {run_id} already has another file.") from error

    def read(self, run_id: str) -> bytes | None:
        if not is_run_id(run_id):
            return None
        try:
            return self.client.get_object(Bucket=self.bucket, Key=file_name(run_id))["Body"].read()
        except self.client.exceptions.NoSuchKey:
            return None

    def delete(self, run_id: str) -> None:
        self.client.delete_object(Bucket=self.bucket, Key=file_name(run_id))


class DynamoRunStore:
    def __init__(self, client: Any, table: str) -> None:
        self.client = client
        self.table = table

    def start(self, run_id: str, document: str, choices: CheckChoices | None, now: str) -> None:
        run = {"status": "checking", "uploaded_at": now, "check_started_at": now, "has_text": True,
               "choices": choices.model_dump_json() if choices else None}
        self.client.transact_write_items(TransactItems=[
            self.new(run_id, "RUN", now, **run), self.new(run_id, "TEXT#NAME", now, document=document),
            self.to_delete(run_id, due_at(now))])

    def finish(self, run_id: str, started: str, log: RunLog, report: Report) -> bool:
        run = self.run(run_id)
        if run is None:
            return False
        uploaded_at = run["uploaded_at"]
        findings = [finding.model_dump() for finding in stored_findings(report)]
        facts = [{name: value for name, value in f.items() if name in FACTS} for f in findings]
        text = [{name: value for name, value in f.items() if name == "id" or name not in FACTS} for f in findings]
        pieces = {"FACTS": packed(facts), "TEXT#FINDINGS": packed(text)}
        steps = [self.finished(run_id, started, log, len(pieces["TEXT#FINDINGS"]))]
        steps += [self.new(run_id, f"{part}#{number:03}", uploaded_at, data=piece)
                  for part, data in pieces.items() for number, piece in enumerate(data, start=1)]
        if len(steps) > MOST_STEPS or sum(map(size_of, steps)) > MOST_BYTES:
            steps = [self.finished(run_id, started, refused_log(log, TOO_MUCH_TEXT), 0)]
        try:
            self.client.transact_write_items(TransactItems=steps)
        except ClientError as error:
            if cancelled_because(error)[:1] == ["ConditionalCheckFailed"]:
                return False
            raise
        return True

    def fail(self, run_id: str, started: str) -> None:
        self.change_check(run_id, "SET #status = :failed", "#status = :checking AND check_started_at = :started",
                          {":failed": "failed", ":checking": "checking", ":started": started})

    def restart(self, run_id: str, last_start: str, now: str) -> bool:
        return self.change_check(
            run_id, "SET #status = :checking, check_started_at = :now",
            "#status IN (:checking, :failed) AND check_started_at = :last_start AND has_text = :yes",
            {":checking": "checking", ":failed": "failed", ":now": now, ":last_start": last_start, ":yes": True})

    def change_check(self, run_id: str, change: str, only_if: str, values: dict[str, Any]) -> bool:
        """Changes the record RUN. False, with nothing changed, if the condition is not met."""
        try:
            self.client.update_item(
                TableName=self.table, Key=self.key(run_id, "RUN"), UpdateExpression=change,
                ConditionExpression=only_if, ExpressionAttributeNames={"#status": "status"},
                ExpressionAttributeValues=typed(values))
        except self.client.exceptions.ConditionalCheckFailedException:
            return False
        return True

    def record(self, run_id: str) -> RunRecord | None:
        if not is_run_id(run_id):  # the table also has partitions that are not a run
            return None
        parts = self.parts(run_id)
        if "RUN" not in parts:
            return None
        run = parts["RUN"]
        pieces = sum(part.startswith("TEXT#FINDINGS#") for part in parts)
        # AWS deletes old records one at a time and in any order, so a part of the text counts as no text. Nor is
        # what is still stored, because deleting it has failed, for anybody any more.
        if not run["has_text"] or "TEXT#NAME" not in parts or pieces < run.get("text_pieces", 0):
            parts = {part: item for part, item in parts.items() if not part.startswith("TEXT#")}
        document = parts["TEXT#NAME"]["document"] if "TEXT#NAME" in parts else None
        log = {**json.loads(run["log"]), "document": document or ""} if "log" in run else None
        findings = []
        if document is not None and log:
            text = {row["id"]: row for row in unpacked(parts, "TEXT#FINDINGS#")}
            findings = [StoredFinding(**row, **{k: v for k, v in text[row["id"]].items() if k != "id"})
                        for row in unpacked(parts, "FACTS#")]
        history = [
            HistoryEntry(number=int(item["number"]), action=item["action"], reviewer=item["reviewer"], at=item["at"],
                         finding_ids=json.loads(item["finding_ids"]), text=parts.get(f"TEXT#{part}", {}).get("text"))
            for part, item in parts.items() if part.startswith("DECISION#")]
        return RunRecord(
            run_id=run_id, uploaded_at=run["uploaded_at"], check_started_at=run["check_started_at"],
            status=run["status"], document=document, log=log, history=history,
            choices=json.loads(run["choices"]) if run["choices"] else None, findings=in_document_order(findings))

    def add(self, run_id: str, entry: HistoryEntry) -> None:
        record = self.record(run_id)
        if record is None:
            raise LookupError(f"There is no run {run_id}.")
        if record.document is None:
            raise DocumentDeleted(run_id)
        part = f"DECISION#{entry.number:05}"
        saved = {**entry.model_dump(exclude={"text", "finding_ids"}), "finding_ids": json.dumps(entry.finding_ids)}
        items = [
            self.new(run_id, part, record.uploaded_at, **saved),
            {"Update": {
                "TableName": self.table, "Key": self.key(run_id, "RUN"),
                "UpdateExpression": "SET #status = :status", "ConditionExpression": "has_text = :yes",
                "ExpressionAttributeNames": {"#status": "status"},
                "ExpressionAttributeValues": typed({":status": status_after(record, entry), ":yes": True})}}]
        if entry.text is not None:
            items.append(self.new(run_id, f"TEXT#{part}", record.uploaded_at, text=entry.text))
        try:
            self.client.transact_write_items(TransactItems=items)
        except ClientError as error:
            reasons = cancelled_because(error)
            if reasons[1:2] == ["ConditionalCheckFailed"]:  # deleted since it was read above
                raise DocumentDeleted(run_id) from error
            # A conflict: AWS is saving another change to this run right now.
            if reasons[:1] == ["ConditionalCheckFailed"] or "TransactionConflict" in reasons:
                raise HistoryChanged from error
            raise

    def count_check(self, now: datetime, most: int) -> bool:
        return self.count_today(CHECKS_PER_DAY, "checks", now, most)

    def count_tour(self, now: datetime, most: int) -> bool:
        return self.count_today(TOURS_PER_DAY, "tours", now, most)

    def count_today(self, partition: str, what: str, now: datetime, most: int) -> bool:
        """When only the answer of AWS is lost, the next try adds one more. So it can count too many, never too few."""
        try:
            self.client.update_item(
                TableName=self.table, Key=self.key(partition, now.astimezone(UTC).date().isoformat()),
                UpdateExpression=f"SET expires_at = :expires_at ADD {what} :one",
                ConditionExpression=f"attribute_not_exists({what}) OR {what} < :most",
                ExpressionAttributeValues=typed({
                    ":one": 1, ":most": most, ":expires_at": int((now + RUN_KEPT).timestamp())}))
        except self.client.exceptions.ConditionalCheckFailedException:
            return False
        return True

    # --- Deleting -------------------------------------------------------------------------

    def mark_deleted(self, run_id: str, now: datetime) -> None:
        for tries_left in reversed(range(MARK_TRIES)):
            run = self.run(run_id)
            steps = [self.to_delete(run_id, now)]
            if run is not None:
                status = run["status"]
                steps.append({"Update": {
                    "TableName": self.table, "Key": self.key(run_id, "RUN"),
                    "UpdateExpression": "SET has_text = :no, #status = :new", "ConditionExpression": "#status = :old",
                    "ExpressionAttributeNames": {"#status": "status"},
                    "ExpressionAttributeValues": typed({
                        ":no": False, ":old": status, ":new": "failed" if status == "checking" else status})}})
            try:
                self.client.transact_write_items(TransactItems=steps)
                return
            except ClientError as error:
                changed = {"ConditionalCheckFailed", "TransactionConflict"}.intersection(cancelled_because(error))
                if not changed or not tries_left:
                    raise
            sleep(0.1)

    def delete_text(self, run_id: str) -> None:
        for part in self.parts(run_id, "TEXT#"):
            self.client.delete_item(TableName=self.table, Key=self.key(run_id, part))

    def deletion_done(self, run_id: str) -> None:
        self.client.delete_item(TableName=self.table, Key=self.key(TO_DELETE, run_id))

    def due(self, now: datetime) -> list[str]:
        return [part for part, item in self.parts(TO_DELETE).items() if item["due"] <= moment(now)]

    def forget_old(self, now: datetime) -> None:
        """DynamoDB does this by itself."""

    # --- Records --------------------------------------------------------------------------

    def run(self, run_id: str) -> dict[str, Any] | None:
        """The record RUN."""
        answer = self.client.get_item(TableName=self.table, Key=self.key(run_id, "RUN"), ConsistentRead=True)
        return plain(answer["Item"]) if "Item" in answer else None

    def key(self, run_id: str, part: str) -> dict:
        return typed({"run_id": run_id, "part": part})

    def to_delete(self, run_id: str, due: datetime) -> dict:
        """One step of a transaction: the run on the list of what to delete, in place of an earlier time."""
        return {"Put": {"TableName": self.table,
                        "Item": typed({"run_id": TO_DELETE, "part": run_id, "due": moment(due)})}}

    def finished(self, run_id: str, started: str, log: RunLog, text_pieces: int) -> dict:
        """One step of a transaction: the end of the check that began at this time, if it still counts."""
        return {"Update": {
            "TableName": self.table, "Key": self.key(run_id, "RUN"),
            "UpdateExpression": "SET #status = :status, #log = :log, text_pieces = :pieces",
            "ConditionExpression": "#status = :checking AND check_started_at = :started",
            "ExpressionAttributeNames": {"#status": "status", "#log": "log"},
            "ExpressionAttributeValues": typed({
                ":status": log.status, ":log": log.model_dump_json(exclude={"document"}),
                ":pieces": text_pieces, ":checking": "checking", ":started": started})}}

    def new(self, run_id: str, part: str, since: str, **values: Any) -> dict:
        """One step of a transaction: a record that must not exist yet, and when AWS may delete it."""
        kept = TEXT_KEPT if part.startswith("TEXT#") else RUN_KEPT
        expires_at = int((datetime.fromisoformat(since) + kept).timestamp())
        return {"Put": {
            "TableName": self.table, "ConditionExpression": "attribute_not_exists(part)",
            "Item": typed({"run_id": run_id, "part": part, "expires_at": expires_at, **values})}}

    def parts(self, run_id: str, prefix: str = "") -> dict[str, dict]:
        """Every record of a run by its part, in order. One answer of AWS holds at most 1 MB, so it asks again."""
        condition, values = "run_id = :run_id", {":run_id": run_id}
        if prefix:
            condition, values = f"{condition} AND begins_with(part, :prefix)", {**values, ":prefix": prefix}
        pages = self.client.get_paginator("query").paginate(
            TableName=self.table, ConsistentRead=True, KeyConditionExpression=condition,
            ExpressionAttributeValues=typed(values))
        return {item["part"]: item for page in pages for item in map(plain, page["Items"])}


def typed(values: dict[str, Any]) -> dict:
    """As DynamoDB wants it: {"a": 1} becomes {"a": {"N": "1"}}."""
    serialize = TypeSerializer().serialize
    return {name: serialize(value) for name, value in values.items()}


def plain(item: dict) -> dict[str, Any]:
    deserialize = TypeDeserializer().deserialize
    return {name: deserialize(value) for name, value in item.items()}


def packed(rows: list[dict]) -> list[bytes]:
    data = gzip.compress(json.dumps(rows).encode())
    return [data[start:start + PIECE] for start in range(0, len(data), PIECE)]


def unpacked(parts: dict[str, dict], prefix: str) -> list[dict]:
    data = b"".join(item["data"].value for part, item in parts.items() if part.startswith(prefix))
    return json.loads(gzip.decompress(data)) if data else []  # a refused run has no findings


def size_of(value: Any) -> int:
    """The bytes of a step of a transaction: all names and values. AWS counts a little less."""
    if isinstance(value, dict):
        return sum(size_of(name) + size_of(inner) for name, inner in value.items())
    return len(value) if isinstance(value, bytes) else len(str(value).encode())


def cancelled_because(error: ClientError) -> list[str]:
    """Why AWS saved nothing: one code for each step of the transaction."""
    return [reason.get("Code", "None") for reason in error.response.get("CancellationReasons", [])]
