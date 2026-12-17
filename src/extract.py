"""Field extraction for circulars, office orders and notices.

The rule engine below runs on every document, with or without a network.
It is deliberately deterministic: the same text always produces the same
fields, and every field carries the snippet it came from, so a user can
see why the tool believes a date.

A language model can add to this (see llm.py) but it never overrides a
value the rules found, and nothing here depends on it.
"""
from __future__ import annotations

import re
from typing import Any

from . import dates_in

NOTICE_NO = re.compile(
    r"\b(?:circular|order|notification|notice|letter)?\s*\b(?:no\.|no|number)\s+"
    r"(?=[A-Za-z0-9\/\-\._]*\d)"
    r"([A-Za-z0-9][A-Za-z0-9\/\-\._]{2,60})",
    re.I,
)
BARE_NO = re.compile(r"\b([A-Z]{2,}[A-Z0-9]*[\/\-][A-Z0-9][A-Z0-9\/\-\._]{3,60})\b")

SUPERSEDE_WORDS = re.compile(
    r"supersed|in supersession of|supersession|cancel|withdraw|rescind|replace|"
    r"stands cancelled|shall stand|amend|modif|corrigend",
    re.I,
)
AMEND_WORDS = re.compile(r"amend|modif|corrigend|partially|to the extent", re.I)
CANCEL_WORDS = re.compile(r"cancel|withdraw|rescind|stands cancelled", re.I)

EFFECTIVE = re.compile(
    r"(?:with\s+effect\s+from|effective\s+from|w\.?e\.?f\.?|comes?\s+into\s+(?:force|effect)\s+(?:from|on)|"
    r"shall\s+(?:come\s+into\s+(?:force|effect)|take\s+effect)\s+(?:from|on|w\.e\.f\.?))",
    re.I,
)
VALID_UNTIL = re.compile(
    r"(?:valid\s+(?:up\s*to|upto|till|until|through)|shall\s+remain\s+in\s+force\s+(?:till|until|up\s*to)|"
    r"in\s+force\s+(?:till|until|up\s*to)|expires?\s+on|expiry\s*(?:date)?\s*[:\-]?|"
    r"applicable\s+(?:till|until|up\s*to))",
    re.I,
)
UNTIL_FURTHER = re.compile(r"until\s+further\s+(?:orders?|notice|instructions?)|till\s+further\s+orders?", re.I)

AUTHORITY_HINT = re.compile(
    r"government of|ministry of|department of|office of the|directorate|commissioner|"
    r"institute of|university|college|municipal|corporation|authority|board|"
    r"dean|registrar|director|principal|secretary|general manager|"
    r"pvt\.? ltd|limited|llp",
    re.I,
)
AUDIENCE = re.compile(
    r"\b(all\s+(?:the\s+)?(?:students?|faculty|staff|employees|residents?|members|officers|"
    r"teachers|workers|citizens|consumers|passengers|customers)[^.\n]{0,60})",
    re.I,
)
KIND = re.compile(r"\b(circular|office\s+order|order|notification|public\s+notice|notice|memo(?:randum)?|gazette)\b", re.I)


# Dots that end an abbreviation, not a sentence. Without this "Circular No.
# ABV/2026/114" is cut in half and the document number is lost.
_ABBREV = re.compile(
    r"(?i)\b(no|nos|ref|refs|dated|date|ltd|pvt|co|dept|govt|dr|mr|mrs|ms|st|viz|etc|"
    r"w\.e\.f|i\.e|e\.g|sr|jr|rs|fig|sec|art|cl)\.(?=\s)"
)
_MASK = "\u2024"


def _sentences(text: str) -> list[str]:
    masked = _ABBREV.sub(lambda m: m.group(0).replace(".", _MASK), text)
    parts = re.split(r"(?<=[.;])\s+|\n{2,}", masked)
    return [p.replace(_MASK, ".").strip() for p in parts if p and p.strip()]


def normalise_no(value: str) -> str:
    """A notice number as it is compared, not as it is printed.

    ABV/ACA/2026/114, abv/aca/2026/114 and ABV / ACA / 2026 / 114 are the
    same circular. Spaces and case are noise; the rest is identity.
    """
    v = (value or "").upper()
    v = re.sub(r"\s+", "", v)
    v = v.strip(" .,;:")
    return v


def _find_notice_no(text: str) -> tuple[str | None, str | None]:
    for m in NOTICE_NO.finditer(text):
        candidate = m.group(1).strip(" .,;:")
        if len(re.sub(r"[^A-Za-z0-9]", "", candidate)) >= 4:
            return candidate, m.group(0).strip()
    m = BARE_NO.search(text)
    if m:
        return m.group(1), m.group(0)
    return None, None


def _find_subject(text: str) -> tuple[str | None, str | None]:
    m = re.search(r"^\s*(?:subject|sub)\s*[:\-]\s*(.+)$", text, re.I | re.M)
    if m:
        return m.group(1).strip(" ."), m.group(0).strip()
    return None, None


def _find_authority(text: str) -> tuple[str | None, str | None]:
    head = text[:600]
    for line in [l.strip() for l in head.splitlines() if l.strip()]:
        if len(line) > 120:
            continue
        if AUTHORITY_HINT.search(line):
            return line.strip(" ,;"), line.strip()
    return None, None


def _find_kind(text: str) -> tuple[str | None, str | None]:
    m = KIND.search(text[:400])
    if m:
        return re.sub(r"\s+", " ", m.group(1)).lower(), m.group(0)
    return None, None


def _find_issued_date(text: str) -> tuple[str | None, str | None]:
    # "Dated: ..." wins, then the first date near the top of the document.
    m = re.search(r"dated?\s*[:\-]?\s*([^\n]{6,40})", text, re.I)
    if m:
        iso = dates_in.parse_date(m.group(1))
        if iso:
            return iso, m.group(0).strip()
    for off, iso in dates_in.find_dates(text):
        if off < 800:
            return iso, text[max(0, off - 25):off + 25].replace("\n", " ").strip()
    return None, None


def _find_effective_from(text: str) -> tuple[str | None, str | None]:
    for m in EFFECTIVE.finditer(text):
        window = text[m.end():m.end() + 80]
        iso = dates_in.parse_date(window)
        if iso:
            return iso, (m.group(0) + window[:40]).strip()
    return None, None


def _find_valid_until(text: str) -> tuple[str | None, str | None]:
    for m in VALID_UNTIL.finditer(text):
        window = text[m.end():m.end() + 80]
        iso = dates_in.parse_date(window)
        if iso:
            return iso, (m.group(0) + window[:40]).strip()
    return None, None


def _find_supersedes(text: str, own_norm: str | None = None) -> list[dict[str, Any]]:
    """Which earlier documents this one replaces, amends or cancels.

    Only sentences that actually carry a supersession verb count, and each
    one must name a document. That keeps "this circular supersedes all
    previous orders" (no number) out of the graph instead of inventing an
    edge to nothing. The document's own number is never a target: it is
    printed in the same header block, often in the same sentence.
    """
    out: list[dict[str, Any]] = []
    for sentence in _sentences(text):
        if not SUPERSEDE_WORDS.search(sentence):
            continue
        relation = "replaces"
        if AMEND_WORDS.search(sentence):
            relation = "amends"
        if CANCEL_WORDS.search(sentence):
            relation = "cancels"
        hits: list[tuple[str, int]] = []
        for m in NOTICE_NO.finditer(sentence):
            hits.append((m.group(1).strip(" .,;:"), m.end()))
        if not hits:
            for m in BARE_NO.finditer(sentence):
                hits.append((m.group(1).strip(" .,;:"), m.end()))
        if not hits:
            continue
        for number, end in hits:
            norm = normalise_no(number)
            if own_norm and norm == own_norm:
                continue
            # The date that belongs to this number is the one printed next to it.
            nearby = dates_in.parse_date(sentence[end:end + 40]) if sentence[end:end + 40].strip() else None
            out.append({
                "notice_no": number,
                "notice_no_norm": norm,
                "dated": nearby or dates_in.first_date(sentence),
                "relation": relation,
                "evidence": sentence[:300],
            })
    # de-duplicate, keeping the first mention of each number
    seen: set[str] = set()
    unique: list[dict[str, Any]] = []
    for item in out:
        key = item["notice_no_norm"]
        if key in seen:
            continue
        seen.add(key)
        unique.append(item)
    return unique


def _find_audience(text: str) -> tuple[str | None, str | None]:
    m = AUDIENCE.search(text)
    if m:
        return m.group(1).strip(" ,."), m.group(0)
    return None, None


def _find_until_further(text: str) -> bool:
    return bool(UNTIL_FURTHER.search(text))


def parse(text: str, source_name: str = "") -> dict[str, Any]:
    """Extract the fields Taaza needs from one document's text."""
    text = (text or "").replace("\r\n", "\n").replace("\u00a0", " ")
    text = re.sub(r"[ \t]+", " ", text)

    notice_no, no_ev = _find_notice_no(text)
    subject, subj_ev = _find_subject(text)
    authority, auth_ev = _find_authority(text)
    kind, kind_ev = _find_kind(text)
    issued, issued_ev = _find_issued_date(text)
    eff_from, eff_ev = _find_effective_from(text)
    until, until_ev = _find_valid_until(text)
    audience, aud_ev = _find_audience(text)
    supersedes = _find_supersedes(text, normalise_no(notice_no) if notice_no else None)

    if not subject:
        # Fall back to the first substantial line after the header block.
        for line in text.splitlines()[:12]:
            line = line.strip()
            if len(line) > 25 and not AUTHORITY_HINT.search(line) and not re.match(r"^(no\.|dated|date)", line, re.I):
                subject, subj_ev = line[:200], line
                break

    fields = {
        "notice_no": notice_no,
        "notice_no_norm": normalise_no(notice_no) if notice_no else None,
        "subject": subject,
        "authority": authority,
        "kind": kind or "notice",
        "issued_date": issued,
        "effective_from": eff_from,
        "valid_until": until,
        "valid_until_phrase": "until further orders" if (not until and _find_until_further(text)) else None,
        "audience": audience,
        "supersedes": supersedes,
    }
    evidence = {
        "notice_no": no_ev,
        "subject": subj_ev,
        "authority": auth_ev,
        "kind": kind_ev,
        "issued_date": issued_ev,
        "effective_from": eff_ev,
        "valid_until": until_ev,
        "audience": aud_ev,
    }
    return {
        "fields": fields,
        "evidence": {k: v for k, v in evidence.items() if v},
        "source_name": source_name,
        "text": text,
        "extractor": "rules",
    }
