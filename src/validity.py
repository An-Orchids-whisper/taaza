"""Is this notice still valid, and what replaced it?

The answer comes from the supersession graph the documents themselves
describe, plus each document's own dates. No model is involved: if two
circulars disagree about who replaced whom, that is a fact about the
documents, not something to average away.
"""
from __future__ import annotations

import datetime as _dt
from typing import Any

from .dates_in import human, today_ist

STATUS_LABEL = {
    "valid": "Still valid",
    "amended": "Valid, as amended",
    "superseded": "No longer valid",
    "cancelled": "Cancelled",
    "expired": "Expired",
    "not_yet_in_force": "Not in force yet",
    "unknown": "Cannot tell",
}


def _date(value: str | None) -> _dt.date | None:
    if not value:
        return None
    try:
        return _dt.date.fromisoformat(value)
    except ValueError:
        return None


def _sort_key(doc: dict[str, Any]) -> tuple:
    issued = _date(doc["fields"].get("issued_date"))
    return (issued or _dt.date.min, doc.get("created_at") or "")


def _successors(doc: dict[str, Any], corpus: list[dict[str, Any]]) -> list[dict[str, Any]]:
    key = doc["fields"].get("notice_no_norm")
    if not key:
        return []
    out = []
    for other in corpus:
        if other["id"] == doc["id"]:
            continue
        for ref in other["fields"].get("supersedes") or []:
            if ref.get("notice_no_norm") == key:
                out.append({"doc": other, "edge": ref})
                break
    out.sort(key=lambda item: _sort_key(item["doc"]), reverse=True)
    return out


def _terminal(doc: dict[str, Any], corpus: list[dict[str, Any]], seen: set[str] | None = None) -> dict[str, Any]:
    """Follow replacements until nothing replaces the current document."""
    seen = seen or set()
    if doc["id"] in seen:
        return doc
    seen.add(doc["id"])
    succ = _successors(doc, corpus)
    if not succ:
        return doc
    return _terminal(succ[0]["doc"], corpus, seen)


def _own_state(doc: dict[str, Any], today: _dt.date) -> str:
    f = doc["fields"]
    until = _date(f.get("valid_until"))
    starts = _date(f.get("effective_from"))
    if starts and starts > today:
        return "not_yet_in_force"
    if until and until < today:
        return "expired"
    return "valid"


def evaluate(doc: dict[str, Any], corpus: list[dict[str, Any]], today: _dt.date | None = None) -> dict[str, Any]:
    """The verdict for one document, with the reasoning a judge or a user can check."""
    today = today or today_ist()
    f = doc["fields"]
    name = f.get("notice_no") or doc.get("source_name") or "this notice"
    label_name = f"No. {name}" if f.get("notice_no") else name
    succ = _successors(doc, corpus)
    reasons: list[str] = []

    if succ:
        edge = succ[0]["edge"]
        repl = succ[0]["doc"]
        relation = edge.get("relation") or "replaces"
        on = repl["fields"].get("issued_date") or edge.get("dated")
        repl_name = repl["fields"].get("notice_no") or repl.get("source_name")
        repl_label = f"No. {repl_name}" if repl["fields"].get("notice_no") else repl_name
        repl_subject = repl["fields"].get("subject")
        repl_state = _own_state(repl, today)

        if relation == "amends":
            status = "amended"
            headline = f"{label_name} is still in force, but it has been amended."
            detail = (
                f"{repl_label} dated {human(on)} amends it"
                + (f" ({repl_subject})" if repl_subject else "")
                + ". Read the two together: the original stands except where the amendment changes it."
            )
        elif relation == "cancels":
            status = "cancelled"
            headline = f"{label_name} has been cancelled."
            detail = f"{repl_label} dated {human(on)} cancels it" + (f" ({repl_subject})" if repl_subject else "") + "."
        else:
            status = "superseded"
            headline = f"{label_name} is no longer valid."
            detail = (
                f"It was replaced on {human(on)} by {repl_label}"
                + (f" ({repl_subject})" if repl_subject else "")
                + "."
            )
        chain = _chain(doc, corpus)
        if status in {"superseded", "cancelled"} and len(chain) > 1:
            last = chain[-1]
            verb = {"replaces": "replaced", "amends": "amended", "cancels": "cancelled"}.get(
                last.get("relation") or "replaces", "replaced"
            )
            detail += f" {repl_label} has itself since been {verb}, by No. {last['notice_no']} dated {human(last['issued_date'])}."
            if repl_state == "expired":
                detail += f" The replacement has also expired, on {human(repl['fields'].get('valid_until'))}."
            elif repl_state == "not_yet_in_force":
                detail += f" The replacement takes effect on {human(repl['fields'].get('effective_from'))}."
            else:
                until = repl["fields"].get("valid_until")
                if until:
                    detail += f" The replacement runs until {human(until)}."
                elif repl["fields"].get("valid_until_phrase"):
                    detail += " The replacement stays in force until further orders."
        if edge.get("evidence"):
            reasons.append(f'The replacement says: "{edge["evidence"]}"')
        replacement = {
            "id": repl["id"],
            "notice_no": repl["fields"].get("notice_no"),
            "subject": repl["fields"].get("subject"),
            "issued_date": repl["fields"].get("issued_date"),
            "state": repl_state,
        }
    else:
        replacement = None
        chain = []
        state = _own_state(doc, today)
        if state == "expired":
            status = "expired"
            headline = f"{label_name} is no longer valid."
            detail = f"It stopped being valid on {human(f.get('valid_until'))}, the date written into it. Nothing has replaced it."
        elif state == "not_yet_in_force":
            status = "not_yet_in_force"
            headline = f"{label_name} is not in force yet."
            detail = f"It takes effect on {human(f.get('effective_from'))}."
        else:
            status = "valid"
            headline = f"{label_name} is still valid."
            if f.get("valid_until"):
                detail = f"It applies until {human(f['valid_until'])} and nothing has replaced it."
            elif f.get("valid_until_phrase"):
                detail = "It applies until further orders and nothing has replaced it."
            elif f.get("effective_from"):
                detail = f"It has applied since {human(f['effective_from'])} and nothing has replaced it."
            else:
                detail = "Nothing in the record replaces it and it carries no expiry date."

    if f.get("issued_date"):
        reasons.insert(0, f"Issued {human(f['issued_date'])}" + (f" by {f['authority']}" if f.get("authority") else "") + ".")
    if f.get("supersedes"):
        names = ", ".join(s.get("notice_no", "") for s in f["supersedes"] if s.get("notice_no"))
        if names:
            reasons.append(f"It supersedes {names}.")

    return {
        "status": status,
        "label": STATUS_LABEL.get(status, status),
        "headline": headline,
        "detail": detail,
        "replacement": replacement,
        "chain": chain,
        "reasons": [r for r in reasons if r],
        "as_of": today.isoformat(),
        "checked_on": human(today.isoformat()),
    }


def _chain(doc: dict[str, Any], corpus: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """The line of documents that replaced this one, oldest first."""
    out: list[dict[str, Any]] = []
    current = doc
    seen: set[str] = set()
    while True:
        succ = _successors(current, corpus)
        if not succ or succ[0]["doc"]["id"] in seen:
            break
        nxt = succ[0]["doc"]
        seen.add(nxt["id"])
        out.append({
            "id": nxt["id"],
            "notice_no": nxt["fields"].get("notice_no"),
            "subject": nxt["fields"].get("subject"),
            "issued_date": nxt["fields"].get("issued_date"),
            "relation": succ[0]["edge"].get("relation"),
        })
        current = nxt
    return out


def find_by_number(corpus: list[dict[str, Any]], number: str) -> dict[str, Any] | None:
    from .extract import normalise_no

    key = normalise_no(number)
    for doc in corpus:
        if doc["fields"].get("notice_no_norm") == key:
            return doc
    return None
