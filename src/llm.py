"""Amazon Bedrock, used for the parts rules are bad at.

The rule engine already knows the document number, the dates and the
supersession sentences. A model is useful for the things that need
reading comprehension: a one-line summary, who a notice is addressed to,
and supersession written in prose the patterns miss ("the circular of
28 November stands modified to that extent").

Two rules keep this honest:
  1. It never overwrites a value the rules found.
  2. If the model is unavailable, wrong, or slow, the document still
     parses and still gets a verdict. Bedrock is an improvement, not a
     dependency.
"""
from __future__ import annotations

import json
import os
import re
from typing import Any

from . import dates_in

DEFAULT_MODEL = "anthropic.claude-3-5-haiku-20241022-v1:0"
PROMPT = """You read Indian official documents: circulars, office orders, notifications.

Return one JSON object and nothing else, with these keys:
{
  "summary": "one sentence, at most 25 words, saying what this document changes for a reader",
  "audience": "who it applies to, or null",
  "effective_from": "YYYY-MM-DD or null",
  "valid_until": "YYYY-MM-DD or null",
  "supersedes": [{"notice_no": "as printed", "dated": "YYYY-MM-DD or null", "relation": "replaces|amends|cancels"}]
}

Rules:
- Only report a document in "supersedes" if this document explicitly says it replaces, amends or cancels that document, and name it.
- Use null rather than guessing. A wrong date is worse than a missing one.
- Dates in the document may be written as 12 December 2026, 12/12/2026 or December 12, 2026. Normalise to YYYY-MM-DD.

DOCUMENT:
"""

RELATIONS = {"replaces", "amends", "cancels"}


def model_id() -> str:
    return os.environ.get("TAAZA_BEDROCK_MODEL", DEFAULT_MODEL)


def available() -> bool:
    if os.environ.get("TAAZA_BEDROCK", "on").lower() in {"off", "0", "false"}:
        return False
    try:
        import boto3  # noqa: F401
    except Exception:  # noqa: BLE001
        return False
    return bool(os.environ.get("AWS_REGION") or os.environ.get("AWS_DEFAULT_REGION"))


def _client():
    import boto3
    from botocore.config import Config

    return boto3.client("bedrock-runtime", config=Config(read_timeout=20, retries={"max_attempts": 1}))


def _clean_json(raw: str) -> dict[str, Any] | None:
    raw = raw.strip()
    if raw.startswith("```"):
        raw = re.sub(r"^```[a-z]*\s*|\s*```$", "", raw, flags=re.I).strip()
    start, end = raw.find("{"), raw.rfind("}")
    if start == -1 or end == -1:
        return None
    try:
        return json.loads(raw[start:end + 1])
    except json.JSONDecodeError:
        return None


def enrich(text: str, fields: dict[str, Any]) -> dict[str, Any]:
    """Ask the model, validate the answer, and hand back only what is usable."""
    if not available():
        return {"used": False, "reason": "bedrock not configured"}
    try:
        client = _client()
        resp = client.converse(
            modelId=model_id(),
            messages=[{"role": "user", "content": [{"text": PROMPT + text[:12000]}]}],
            inferenceConfig={"maxTokens": 700, "temperature": 0},
        )
        raw = resp["output"]["message"]["content"][0]["text"]
    except Exception as exc:  # noqa: BLE001 - the tool must survive this
        return {"used": False, "reason": f"bedrock error: {type(exc).__name__}"}

    parsed = _clean_json(raw)
    if not parsed:
        return {"used": False, "reason": "model returned no JSON"}

    fills: dict[str, Any] = {}
    summary = (parsed.get("summary") or "").strip()
    if summary:
        fills["summary"] = summary[:300]

    audience = (parsed.get("audience") or "").strip() if isinstance(parsed.get("audience"), str) else ""
    if audience and not fields.get("audience"):
        fills["audience"] = audience[:160]

    for key in ("effective_from", "valid_until"):
        value = parsed.get(key)
        iso = dates_in.parse_date(value) if isinstance(value, str) else None
        if iso and not fields.get(key):
            fills[key] = iso

    extra: list[dict[str, Any]] = []
    known = {s.get("notice_no_norm") for s in (fields.get("supersedes") or [])}
    for item in parsed.get("supersedes") or []:
        if not isinstance(item, dict):
            continue
        number = (item.get("notice_no") or "").strip()
        if not number or len(number) < 4:
            continue
        from .extract import normalise_no

        norm = normalise_no(number)
        if norm in known:
            continue
        relation = item.get("relation") if item.get("relation") in RELATIONS else "replaces"
        extra.append({
            "notice_no": number,
            "notice_no_norm": norm,
            "dated": dates_in.parse_date(item.get("dated") or "") if item.get("dated") else None,
            "relation": relation,
            "evidence": "read by the model from the document text",
            "from_model": True,
        })
        known.add(norm)

    return {
        "used": True,
        "model": model_id(),
        "fills": fills,
        "extra_supersedes": extra,
        "reason": "ok",
    }
