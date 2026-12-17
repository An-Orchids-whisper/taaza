"""Date handling for Indian official documents.

Circulars and office orders write dates in several ways and are rarely
machine friendly. Everything here works on plain text and returns
ISO dates (YYYY-MM-DD) so the rest of the code never sees a format
it has to guess about.
"""
from __future__ import annotations

import datetime as _dt
import re

MONTHS = {
    "jan": 1, "january": 1,
    "feb": 2, "february": 2,
    "mar": 3, "march": 3,
    "apr": 4, "april": 4,
    "may": 5,
    "jun": 6, "june": 6,
    "jul": 7, "july": 7,
    "aug": 8, "august": 8,
    "sep": 9, "sept": 9, "september": 9,
    "oct": 10, "october": 10,
    "nov": 11, "november": 11,
    "dec": 12, "december": 12,
}

_MONTH_RE = "(" + "|".join(sorted(MONTHS, key=len, reverse=True)) + ")"

# 12 December 2026 / 12th Dec 2026 / 12-Dec-2026
_DMY_NAME = re.compile(r"\b(\d{1,2})(?:st|nd|rd|th)?[\s\-\.]+" + _MONTH_RE + r"[\s\-,\.]+(\d{4})\b", re.I)
# December 12, 2026
_MDY_NAME = re.compile(r"\b" + _MONTH_RE + r"[\s\-\.]+(\d{1,2})(?:st|nd|rd|th)?,?[\s\-]+(\d{4})\b", re.I)
# 12/12/2026, 12-12-2026, 12.12.2026
_NUMERIC = re.compile(r"\b(\d{1,2})[\/\-\.](\d{1,2})[\/\-\.](\d{4})\b")


def _iso(y: int, m: int, d: int) -> str | None:
    try:
        return _dt.date(y, m, d).isoformat()
    except ValueError:
        return None


def find_dates(text: str) -> list[tuple[int, str]]:
    """Every date in the text, as (character offset, ISO date), in order."""
    found: list[tuple[int, str]] = []
    for m in _DMY_NAME.finditer(text):
        iso = _iso(int(m.group(3)), MONTHS[m.group(2).lower()], int(m.group(1)))
        if iso:
            found.append((m.start(), iso))
    for m in _MDY_NAME.finditer(text):
        iso = _iso(int(m.group(3)), MONTHS[m.group(1).lower()], int(m.group(2)))
        if iso:
            found.append((m.start(), iso))
    for m in _NUMERIC.finditer(text):
        d, mo, y = int(m.group(1)), int(m.group(2)), int(m.group(3))
        iso = _iso(y, mo, d)
        if iso:
            found.append((m.start(), iso))
    found.sort(key=lambda p: p[0])
    # A single written date can match more than one pattern; keep the first hit
    # at each offset.
    seen_offsets: set[int] = set()
    out: list[tuple[int, str]] = []
    for off, iso in found:
        if off in seen_offsets:
            continue
        seen_offsets.add(off)
        out.append((off, iso))
    return out


def first_date(text: str) -> str | None:
    dates = find_dates(text)
    return dates[0][1] if dates else None


def parse_date(text: str) -> str | None:
    """ISO date for a short string that should be exactly one date."""
    text = (text or "").strip()
    if not text:
        return None
    dates = find_dates(text)
    return dates[0][1] if dates else None


def today_ist() -> _dt.date:
    return (_dt.datetime.utcnow() + _dt.timedelta(hours=5, minutes=30)).date()


def human(iso: str | None) -> str:
    """2026-12-19 -> 19 December 2026. Judges and users read prose, not ISO."""
    if not iso:
        return ""
    try:
        d = _dt.date.fromisoformat(iso)
    except ValueError:
        return iso
    return f"{d.day} {d.strftime('%B')} {d.year}"
