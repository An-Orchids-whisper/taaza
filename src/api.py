"""The HTTP surface, shared by the local server and the Lambda handler.

Every route returns (status, headers, body bytes) so the same code runs
under http.server on a laptop and API Gateway in the cloud.
"""
from __future__ import annotations

import base64
import json
import os
import re
import tempfile
from typing import Any
from urllib.parse import parse_qs, unquote

from . import extract, llm, ocr, validity
from .store import build_store

MAX_UPLOAD = 12 * 1024 * 1024
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WEB_DIR = os.path.join(BASE_DIR, "web")
SAMPLES_DIR = os.path.join(BASE_DIR, "samples")
MIME = {
    ".html": "text/html; charset=utf-8",
    ".js": "application/javascript; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".svg": "image/svg+xml",
    ".ico": "image/x-icon",
    ".json": "application/json",
    ".png": "image/png",
}

_STORE = None


def store():
    global _STORE
    if _STORE is None:
        _STORE = build_store()
    return _STORE


def _json(status: int, payload: Any) -> tuple[int, dict[str, str], bytes]:
    return status, {"content-type": "application/json; charset=utf-8"}, json.dumps(payload, ensure_ascii=False).encode()


def _not_found() -> tuple[int, dict[str, str], bytes]:
    return _json(404, {"error": "not found"})


def _with_verdicts(docs: list[dict[str, Any]], corpus: list[dict[str, Any]] | None = None) -> list[dict[str, Any]]:
    """Public shape of a notice, with the verdict computed against the whole file.

    The corpus matters: a notice's validity depends on documents other than
    itself, so passing only the notice would always answer "valid".
    """
    corpus = corpus if corpus is not None else docs
    out = []
    for doc in docs:
        verdict = validity.evaluate(doc, corpus)
        out.append({
            "id": doc["id"],
            "fields": doc["fields"],
            "evidence": doc.get("evidence", {}),
            "source_name": doc.get("source_name"),
            "extractor": doc.get("extractor"),
            "ocr": doc.get("ocr"),
            "summary": doc["fields"].get("summary"),
            "created_at": doc.get("created_at"),
            "text": (doc.get("text") or "")[:20000],
            "verdict": verdict,
        })
    return out


def _read_text(payload: dict[str, Any]) -> tuple[str, str, bytes | None]:
    """Text for the parser, plus the engine that read it."""
    if payload.get("text"):
        return payload["text"], "pasted text", None
    filename = payload.get("filename") or "upload"
    raw = payload.get("content_base64")
    if not raw:
        raise ValueError("send either text or content_base64")
    data = base64.b64decode(raw)
    if len(data) > MAX_UPLOAD:
        raise ValueError("file is larger than 12 MB")
    suffix = os.path.splitext(filename)[1] or ".bin"
    with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as fh:
        fh.write(data)
        path = fh.name
    try:
        text, engine = ocr.extract_text(path, filename, data)
    finally:
        try:
            os.unlink(path)
        except OSError:
            pass
    if not text.strip():
        raise ValueError("no readable text found in that file")
    return text, engine, data


def ingest(payload: dict[str, Any]) -> dict[str, Any]:
    text, engine, data = _read_text(payload)
    filename = payload.get("filename") or "pasted text"
    doc = extract.parse(text, filename)
    doc["ocr"] = engine

    enrichment = llm.enrich(text, doc["fields"])
    if enrichment.get("used"):
        doc["extractor"] = "rules + bedrock"
        doc["model"] = enrichment.get("model")
        for key, value in (enrichment.get("fills") or {}).items():
            if not doc["fields"].get(key):
                doc["fields"][key] = value
        for item in enrichment.get("extra_supersedes") or []:
            doc["fields"]["supersedes"].append(item)
    else:
        doc["extractor"] = "rules"
        doc["model_note"] = enrichment.get("reason")

    if data:
        doc["stored_bytes"] = len(data)
        doc["s3_key"] = save_original(doc, filename, data)

    saved = store().put(doc)
    corpus = store().all()
    verdict = validity.evaluate(saved, corpus)
    return {"notice": _with_verdicts([saved], corpus)[0], "verdict": verdict}


def save_original(doc: dict[str, Any], filename: str, data: bytes) -> str | None:
    bucket = os.environ.get("TAAZA_BUCKET")
    if not bucket:
        return None
    try:
        import boto3

        key = f"originals/{doc['id']}/{re.sub(r'[^A-Za-z0-9._-]', '_', filename)}"
        boto3.client("s3").put_object(Bucket=bucket, Key=key, Body=data, ContentType="application/octet-stream")
        return key
    except Exception:  # noqa: BLE001 - storage of the original is not worth failing the request
        return None


STOPWORDS = {
    "is", "the", "a", "an", "of", "for", "to", "in", "on", "and", "or", "this", "that", "still",
    "valid", "notice", "circular", "order", "what", "which", "has", "have", "was", "does", "do",
    "replaced", "superseded", "expired", "expire", "apply", "applies", "now", "today", "can",
    "i", "me", "my", "we", "our", "it", "its", "no", "number", "please", "tell", "know", "want",
}


def _tokens(text: str) -> set[str]:
    return {w for w in re.findall(r"[a-z0-9]+", (text or "").lower()) if len(w) > 2 and w not in STOPWORDS}


def ask(question: str) -> dict[str, Any]:
    """Answer "is this still valid" for a notice named in the question."""
    corpus = store().all()
    if not corpus:
        return {"answer": "There are no notices loaded yet. Add one first.", "matches": []}

    number = re.search(r"\b([A-Z]{2,}[A-Z0-9]*[\/\-][A-Z0-9][A-Z0-9\/\-\.]{3,})", question)
    doc = validity.find_by_number(corpus, number.group(1)) if number else None

    if not doc:
        scored = []
        q = _tokens(question)
        for candidate in corpus:
            hay = _tokens(" ".join(str(candidate["fields"].get(k) or "") for k in
                                  ("notice_no", "subject", "authority", "audience", "summary")))
            hay |= _tokens(candidate.get("text", "")[:1500])
            score = len(q & hay)
            if score:
                scored.append((score, candidate))
        scored.sort(key=lambda pair: (pair[0], pair[1]["fields"].get("issued_date") or ""), reverse=True)
        if scored and scored[0][0] >= 2:
            doc = scored[0][1]

    if not doc:
        return {
            "answer": "I could not match that to a notice in the corpus. Try the notice number, or upload the document.",
            "matches": [],
        }

    verdict = validity.evaluate(doc, corpus)
    return {
        "answer": f"{verdict['headline']} {verdict['detail']}",
        "notice": _with_verdicts([doc], corpus)[0],
        "verdict": verdict,
        "matches": [doc["id"]],
    }


def _static(path: str) -> tuple[int, dict[str, str], bytes]:
    rel = "index.html" if path in ("", "/") else unquote(path.lstrip("/"))
    full = os.path.normpath(os.path.join(WEB_DIR, rel))
    if not full.startswith(os.path.abspath(WEB_DIR)) or not os.path.isfile(full):
        return _not_found()
    ext = os.path.splitext(full)[1].lower()
    with open(full, "rb") as fh:
        body = fh.read()
    return 200, {"content-type": MIME.get(ext, "application/octet-stream")}, body


def handle(method: str, path: str, query: str = "", body: bytes = b"") -> tuple[int, dict[str, str], bytes]:
    path = path or "/"
    try:
        if path == "/api/health":
            return _json(200, {"ok": True, "backend": "dynamodb" if os.environ.get("TAAZA_TABLE") else "sqlite",
                               "ocr": os.environ.get("TAAZA_OCR", "local"),
                               "bedrock": llm.available()})

        if path == "/api/notices" and method == "GET":
            return _json(200, {"notices": _with_verdicts(store().all())})

        if path == "/api/notices" and method == "POST":
            payload = json.loads(body or b"{}")
            return _json(201, ingest(payload))

        if path == "/api/ask" and method == "POST":
            payload = json.loads(body or b"{}")
            question = (payload.get("question") or "").strip()
            if not question:
                return _json(400, {"error": "ask a question"})
            return _json(200, ask(question))

        m = re.match(r"^/api/notices/([A-Za-z0-9._\-]+)$", path)
        if m:
            doc_id = m.group(1)
            doc = store().get(doc_id)
            if not doc:
                return _json(404, {"error": "no such notice"})
            if method == "DELETE":
                store().delete(doc_id)
                return _json(200, {"deleted": doc_id})
            corpus = store().all()
            return _json(200, {"notice": _with_verdicts([doc], corpus)[0], "verdict": validity.evaluate(doc, corpus)})

        if path == "/api/samples" and method == "POST":
            loaded = []
            if os.path.isdir(SAMPLES_DIR):
                for name in sorted(os.listdir(SAMPLES_DIR)):
                    if not name.endswith(".txt"):
                        continue
                    with open(os.path.join(SAMPLES_DIR, name), encoding="utf-8") as fh:
                        text = fh.read()
                    parsed = extract.parse(text, name)
                    norm = parsed["fields"].get("notice_no_norm")
                    if norm and store().find_by_number(norm):
                        continue
                    loaded.append(ingest({"text": text, "filename": name})["notice"]["id"])
            return _json(200, {"loaded": loaded, "notices": _with_verdicts(store().all())})

        if path.startswith("/api/"):
            return _not_found()

        return _static(path)
    except ValueError as exc:
        return _json(400, {"error": str(exc)})
    except ocr.OcrError as exc:
        return _json(422, {"error": str(exc)})
    except Exception as exc:  # noqa: BLE001 - a demo should explain, not 500 silently
        return _json(500, {"error": f"{type(exc).__name__}: {exc}"})
