"""Where notices live.

Two implementations behind one interface: SQLite for local runs, DynamoDB
for the deployed stack. The rest of the code never learns which is in use.
"""
from __future__ import annotations

import json
import os
import re
import sqlite3
import time
import uuid
from typing import Any

from .extract import normalise_no


def make_id(notice_no: str | None, text: str) -> str:
    """A readable, stable-ish id: the notice number when there is one."""
    if notice_no:
        slug = re.sub(r"[^a-z0-9]+", "-", notice_no.lower()).strip("-")
        if slug:
            return slug[:60]
    return "notice-" + uuid.uuid4().hex[:10]


class LocalStore:
    def __init__(self, path: str):
        self.path = path
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with self._conn() as conn:
            conn.execute(
                "CREATE TABLE IF NOT EXISTS notices ("
                " id TEXT PRIMARY KEY, notice_no_norm TEXT, doc TEXT NOT NULL, created_at TEXT)"
            )
            conn.execute("CREATE INDEX IF NOT EXISTS idx_norm ON notices(notice_no_norm)")

    def _conn(self):
        conn = sqlite3.connect(self.path)
        conn.row_factory = sqlite3.Row
        return conn

    def put(self, doc: dict[str, Any]) -> dict[str, Any]:
        norm = doc["fields"].get("notice_no_norm")
        existing = self.find_by_number(norm) if norm else None
        if existing:
            doc = {**existing, **doc, "id": existing["id"]}
        else:
            doc["id"] = doc.get("id") or make_id(doc["fields"].get("notice_no"), doc.get("text", ""))
        doc["created_at"] = doc.get("created_at") or time.strftime("%Y-%m-%dT%H:%M:%S%z")
        with self._conn() as conn:
            conn.execute(
                "INSERT INTO notices (id, notice_no_norm, doc, created_at) VALUES (?,?,?,?) "
                "ON CONFLICT(id) DO UPDATE SET doc=excluded.doc, notice_no_norm=excluded.notice_no_norm",
                (doc["id"], norm, json.dumps(doc, ensure_ascii=False), doc["created_at"]),
            )
        return doc

    def get(self, doc_id: str) -> dict[str, Any] | None:
        with self._conn() as conn:
            row = conn.execute("SELECT doc FROM notices WHERE id=?", (doc_id,)).fetchone()
        return json.loads(row["doc"]) if row else None

    def find_by_number(self, norm: str | None) -> dict[str, Any] | None:
        if not norm:
            return None
        with self._conn() as conn:
            row = conn.execute("SELECT doc FROM notices WHERE notice_no_norm=?", (norm,)).fetchone()
        return json.loads(row["doc"]) if row else None

    def all(self) -> list[dict[str, Any]]:
        with self._conn() as conn:
            rows = conn.execute("SELECT doc FROM notices ORDER BY created_at DESC").fetchall()
        return [json.loads(r["doc"]) for r in rows]

    def delete(self, doc_id: str) -> bool:
        with self._conn() as conn:
            cur = conn.execute("DELETE FROM notices WHERE id=?", (doc_id,))
        return cur.rowcount > 0


class DynamoStore:
    """DynamoDB, one table, the document kept as a JSON attribute.

    A demo corpus is tens of documents, so a scan is honest here. At real
    volume the supersession lookups would move to a GSI keyed on the
    documents a notice points at, and this class would grow a query.
    """

    def __init__(self, table_name: str, endpoint_url: str | None = None):
        import boto3

        # endpoint_url is how the same adapter talks to DynamoDB Local, which
        # is AWS's own local build of the service. No code changes, one URL.
        kwargs = {}
        if endpoint_url:
            kwargs["endpoint_url"] = endpoint_url
            # DynamoDB Local still wants a signature, and accepts any key.
            if not os.environ.get("AWS_ACCESS_KEY_ID"):
                kwargs["aws_access_key_id"] = "local"
                kwargs["aws_secret_access_key"] = "local"
        region = os.environ.get("TAAZA_AWS_REGION") or os.environ.get("AWS_REGION") or "us-east-1"
        self.table = boto3.resource("dynamodb", region_name=region, **kwargs).Table(table_name)

    def put(self, doc: dict[str, Any]) -> dict[str, Any]:
        norm = doc["fields"].get("notice_no_norm")
        existing = self.find_by_number(norm) if norm else None
        if existing:
            doc = {**existing, **doc, "id": existing["id"]}
        else:
            doc["id"] = doc.get("id") or make_id(doc["fields"].get("notice_no"), doc.get("text", ""))
        doc["created_at"] = doc.get("created_at") or time.strftime("%Y-%m-%dT%H:%M:%S%z")
        self.table.put_item(Item={
            "id": doc["id"],
            "notice_no_norm": norm or "",
            "created_at": doc["created_at"],
            "doc": json.dumps(doc, ensure_ascii=False),
        })
        return doc

    def get(self, doc_id: str) -> dict[str, Any] | None:
        item = self.table.get_item(Key={"id": doc_id}).get("Item")
        return json.loads(item["doc"]) if item else None

    def find_by_number(self, norm: str | None) -> dict[str, Any] | None:
        if not norm:
            return None
        for doc in self.all():
            if doc["fields"].get("notice_no_norm") == norm:
                return doc
        return None

    def all(self) -> list[dict[str, Any]]:
        from boto3.dynamodb.conditions import Attr

        items: list[dict[str, Any]] = []
        kwargs: dict[str, Any] = {}
        while True:
            page = self.table.scan(**kwargs)
            items.extend(page.get("Items", []))
            if "LastEvaluatedKey" not in page:
                break
            kwargs["ExclusiveStartKey"] = page["LastEvaluatedKey"]
        docs = [json.loads(i["doc"]) for i in items]
        docs.sort(key=lambda d: d.get("created_at") or "", reverse=True)
        return docs

    def delete(self, doc_id: str) -> bool:
        self.table.delete_item(Key={"id": doc_id})
        return True


def build_store():
    """Pick the backend from the environment. Same call site either way."""
    table = os.environ.get("TAAZA_TABLE")
    endpoint = os.environ.get("TAAZA_DDB_ENDPOINT")
    if endpoint:
        return DynamoStore(table or "taaza", endpoint_url=endpoint)
    if table:
        return DynamoStore(table)
    return LocalStore(os.environ.get("TAAZA_DB", "data/taaza.db"))
