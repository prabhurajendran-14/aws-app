"""What is really stored, on a laptop or in the stand-in for AWS, for tests that look behind the interfaces."""
import gzip
import sqlite3

import boto3
from boto3.dynamodb.types import Binary, TypeDeserializer


def table_items(storage):
    """Every record of the DynamoDB table, as plain values."""
    read = TypeDeserializer().deserialize
    pages = boto3.client("dynamodb").get_paginator("scan").paginate(TableName=storage.table)
    return [{name: read(value) for name, value in item.items()} for page in pages for item in page["Items"]]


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
        return {item["run_id"] for item in table_items(storage)}
    if not storage.database().exists():
        return set()
    conn = sqlite3.connect(storage.database())
    try:
        return {row[0] for row in conn.execute("SELECT run_id FROM runs")}
    finally:
        conn.close()
