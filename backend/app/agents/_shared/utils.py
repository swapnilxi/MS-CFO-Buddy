"""Shared helpers used by every agent's `plan` and tools."""

from __future__ import annotations

import json
import os
import re
from typing import Optional

_DATA_PATH = os.path.join(
    os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
    "data",
    "sample_data.json",
)


def load_sample_data() -> dict:
    """Load the canonical sample dataset (tools depend on this shape)."""
    with open(_DATA_PATH) as f:
        return json.load(f)


# ---- text parsing -------------------------------------------------

_NUM_RE = re.compile(r"-?\d+(?:\.\d+)?")
_PCT_RE = re.compile(r"(-?\d+(?:\.\d+)?)\s*%")


def extract_number(text: str) -> Optional[float]:
    """First plain number in the text (commas / $ / % stripped)."""
    cleaned = text.replace(",", "").replace("$", "").replace("$", "")
    m = _NUM_RE.search(cleaned)
    return float(m.group()) if m else None


def extract_percentage(text: str) -> Optional[float]:
    """First explicit `X%` value."""
    m = _PCT_RE.search(text)
    return float(m.group(1)) if m else None


_SERIES_RE = re.compile(r"-?\d+(?:\.\d+)?")

# Pass 1: drop bare quarter / fiscal-period markers. We deliberately do
# NOT swallow a trailing year here — letting the regex grab "Q3 150" as
# one chunk would silently steal "150" from a value like "Q3 150.5Cr".
_LABEL_RE = re.compile(
    r"\b(?:"
    r"[1-4]\s*[Qq]\s*\d{2,4}"      # 1Q25, 2Q2025
    r"|[Qq]\s*[1-4]"                # Q1, Q2, Q3, Q4
    r"|FY\s*\d{2,4}"
    r"|H[12]\s*\d{2,4}"
    r"|CY\s*\d{2,4}"
    r")\b",
    re.IGNORECASE,
)
# Pass 2: drop full date tokens BEFORE the standalone-year pass. The
# Q-label regex above doesn't touch "2025-03-15", "2025.03", "2025/03",
# etc., and `\b(?:19|20)\d{2}\b` only strips the leading year — leaving
# behind ".03" or "-03-15" that would then read as bogus metric values
# ("Previous 2025.03" in the QoQ card). Match the whole date as one
# chunk so the year, separators, and month/day all disappear together.
_DATE_RE = re.compile(
    r"\b(?:19|20)\d{2}[./\-](?:0?[1-9]|1[0-2])(?:[./\-](?:0?[1-9]|[12]\d|3[01]))?\b"
)
# Pass 3: drop standalone 4-digit calendar years (1900-2099). In a QoQ
# context these are metadata ("Q1 2025"), not metric values — real
# quarterly figures from a 2020s company sit well outside this range
# once units are stripped, so the risk of eating a real value is low.
_YEAR_RE = re.compile(r"\b(?:19|20)\d{2}\b")


def _looks_like_year(value: float) -> bool:
    """True when a parsed number is suspiciously calendar-shaped — either
    an integer year (1900–2099) or a YYYY.MM float (e.g. 2025.03 left
    over from a date token the date regex missed). Used to drop noise
    from the QoQ extraction so a date sneaking through doesn't surface
    as a "metric" in the QoQ card."""
    if 1900 <= value <= 2099:
        if value == int(value):
            return True
        frac = round(value - int(value), 4)
        # Treat YYYY.MM and YYYY.MM-ish floats as years.
        # 2025.01 — 2025.12 inclusive.
        if 0 < frac <= 0.12:
            return True
    return False


def extract_number_series(text: str) -> list[float]:
    """Pull every numeric value out of `text` in order, after stripping
    quarter/fiscal-period labels, full date tokens, and standalone
    calendar years. So "Q1 2025: 100, Q2 2025: 120, Q3 2025: 150" →
    [100, 120, 150] and "as of 2025-03-15: revenue 100, 120" →
    [100, 120]. Final pass drops year-shaped survivors (e.g. 2025.03)
    so a leaked date never reads as a quarterly metric value."""
    if not text:
        return []
    cleaned = _LABEL_RE.sub(" ", text)
    cleaned = _DATE_RE.sub(" ", cleaned)
    cleaned = _YEAR_RE.sub(" ", cleaned)
    cleaned = cleaned.replace(",", "").replace("$", "").replace("$", "")
    parsed = [float(m) for m in _SERIES_RE.findall(cleaned)]
    return [n for n in parsed if not _looks_like_year(n)]


def extract_metric_label(text: str) -> Optional[str]:
    """Best-effort metric name detection for QoQ-style asks. Looks for
    a small whitelist of CFO-relevant labels in the user message and
    returns the canonical form (so the tool's summary line reads as
    "Revenue QoQ: …" instead of "value QoQ: …"). None when nothing
    obvious matches — the tool then falls back to "value"."""
    if not text:
        return None
    t = text.lower()
    candidates = [
        ("revenue", "Revenue"),
        ("gmv", "GMV"),
        ("ebitda", "EBITDA"),
        ("net income", "Net Income"),
        ("net profit", "Net Profit"),
        ("gross profit", "Gross Profit"),
        ("gross margin", "Gross Margin"),
        ("operating income", "Operating Income"),
        ("operating margin", "Operating Margin"),
        ("active users", "Active Users"),
        ("mau", "MAU"),
        ("dau", "DAU"),
        ("arpu", "ARPU"),
        ("cac", "CAC"),
        ("ltv", "LTV"),
        ("orders", "Orders"),
        ("bookings", "Bookings"),
    ]
    for key, canonical in candidates:
        if key in t:
            return canonical
    return None


_AMT_RE = re.compile(
    r"(\d+(?:\.\d+)?)\s*(cr|crore|crores|l|lakh|lakhs|lac|k|m|mn)?",
    flags=re.IGNORECASE,
)


def extract_amount_inr(text: str) -> Optional[float]:
    """
    Parse Indian-style money: '40L', '1.2Cr', '5 lakh', '300k', '2M'.

    Returns the absolute value in rupees, or None if no recognised amount.
    """
    cleaned = text.replace(",", "").replace("$", "").lower()
    m = _AMT_RE.search(cleaned)
    if not m:
        return None
    n = float(m.group(1))
    unit = (m.group(2) or "").lower()
    if unit in ("cr", "crore", "crores"):
        return n * 1_000_000_000
    if unit in ("l", "lakh", "lakhs", "lac"):
        return n * 1_000_000
    if unit in ("k",):
        return n * 1_000
    if unit in ("m", "mn"):
        return n * 1_000_000
    return n


def match_any(text: str, keywords: list[str]) -> bool:
    t = text.lower()
    return any(k.lower() in t for k in keywords)


# ---- formatting ---------------------------------------------------

def format_inr(value: Optional[float]) -> str:
    """Compact Compact USD formatter."""
    if value is None:
        return "—"
    av = abs(value)
    sign = "-" if value < 0 else ""
    if av >= 1_000_000_000:
        return f"{sign}${av / 1_000_000_000:.2f}B"
    if av >= 1_000_000:
        return f"{sign}${av / 1_000_000:.1f}M"
    if av >= 1_000:
        return f"{sign}${av / 1_000:.1f}k"
    return f"{sign}${av:.0f}"


def format_months(value: Optional[float]) -> str:
    if value is None:
        return "—"
    return f"{value:.1f} mo"
