"""What is really stored, on a laptop or in the stand-in for AWS, for tests that look behind the interfaces."""
import gzip
import io
import sqlite3
import tempfile
import zipfile
from pathlib import Path

import boto3
from boto3.dynamodb.types import Binary, TypeDeserializer


def table_items(storage):
    """Every record of the DynamoDB table, as plain values."""
    read = TypeDeserializer().deserialize
    pages = boto3.client("dynamodb").get_paginator("scan").paginate(TableName=storage.table)
    return [{name: read(value) for name, value in item.items()} for page in pages for item in page["Items"]]


def run_items(storage):
    """The records of runs, without the list of what is still to delete and the numbers of the days."""
    others = ("TO-DELETE", "CHECKS-PER-DAY", "TOURS-PER-DAY")
    return [item for item in table_items(storage) if item["run_id"] not in others]


def unpacked(items):
    """Every value of these records as one text, with gzip undone."""
    return "\n".join(gzip.decompress(value.value).decode() if isinstance(value, Binary) else str(value)
                     for item in items for value in item.values())


def saved_files(storage):
    """The original files, by name."""
    if storage.kind == "local":
        return {path.name: path.read_bytes() for path in storage.uploads().glob("*")}
    s3 = boto3.client("s3")
    names = [entry["Key"] for entry in s3.list_objects_v2(Bucket=storage.bucket).get("Contents", [])]
    return {name: s3.get_object(Bucket=storage.bucket, Key=name)["Body"].read() for name in names}


def saved_runs(storage):
    """The IDs of all saved runs."""
    if storage.kind == "aws":
        return {item["run_id"] for item in run_items(storage)}
    if not storage.database().exists():
        return set()
    conn = sqlite3.connect(storage.database())
    try:
        return {row[0] for row in conn.execute("SELECT run_id FROM runs")}
    finally:
        conn.close()


def everything_stored(folder, storage):
    """All that is kept anywhere, to search for text that must be gone: the raw bytes and the names of every file
    in the test's folder and among the temporary files, so also SQLite's -wal and -journal, the working copies and
    the logs. With AWS also every record and every file there. What is compressed is searched unpacked as well."""
    found = []
    for root in (Path(folder), Path(tempfile.gettempdir())):
        for path in root.rglob("*"):
            found += [str(path.relative_to(root)), *(contents(path.read_bytes()) if path.is_file() else ())]
    if storage.kind == "aws":
        found.append(unpacked(table_items(storage)))
        for name, data in saved_files(storage).items():
            found += [name, *contents(data)]
    return "\n".join(found)


def contents(data):
    """The bytes as text, and those of every part when it is a Word file. latin-1 has a sign for each byte."""
    parts = [data]
    if zipfile.is_zipfile(io.BytesIO(data)):
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            parts += [archive.read(name) for name in archive.namelist()]
    return [part.decode("latin-1") for part in parts]
