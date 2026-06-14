"""
Filename → (quarter, year, doc_type) parser for ingested financial reports.

The CFOBuddy pgvector table stores a JSONB `metadata` column for every chunk,
but until now we only filled `content_type` / `size_bytes` there. Without
chronology a query like *"What did Microsoft guide for Q3 2024?"* can pull Q1 2023
chunks back with no way to tell — this module fixes that by deriving structured
period + report-type fields from the filename + path.

Pure functions, no I/O. Safe to call from both the async FastAPI path
(main.py /upload) and the sync CLI loaders (scripts/dataloader.py, scripts/
init_microsoft_cfobuddy.py).
"""

from __future__ import annotations

import logging
import re
from pathlib import Path

logger = logging.getLogger("rag_engine")


DOC_TYPES = (
    "earnings_remarks",
    "earnings_presentation",
    "press_release",
    "annual_report",
    "investor_update",
    "earnings_intelligence",
    "other",
)


# Q1-2024 / Q1_2024 / Q1 2024 (case-insensitive, hyphen/underscore/space separator)
_QUARTER_YEAR_RE = re.compile(r"[Qq]([1-4])[-_ ]?(\d{4})")
# Standalone 4-digit year for annual reports / multi-quarter docs. Uses
# digit-aware lookarounds instead of \b because filenames like "FY2025"
# have no word boundary between the letter and the year.
_YEAR_RE = re.compile(r"(?<!\d)(20\d{2})(?!\d)")
# Two-digit year suffix like "March-26" → 2026 (only triggers if no 4-digit hit)
_SHORT_YEAR_RE = re.compile(r"-(\d{2})(?:\.[A-Za-z0-9]+)?$")

# Substrings that map a path to a doc_type. Order matters — more specific
# patterns first. All comparisons are case-insensitive.
_DOC_TYPE_RULES = [
    ("earnings-prepared-remarks", "earnings_remarks"),
    ("earnings-presentation",     "earnings_presentation"),
    ("press-release",             "press_release"),
    ("microsoft-reports-q",       "press_release"),   # filename form
    ("annual-report",             "annual_report"),
    ("earnings_intelligence",     "earnings_intelligence"),
    ("earnings-intelligence",     "earnings_intelligence"),
    ("investor-update",           "investor_update"),
    ("investor_update",           "investor_update"),
]


def _detect_doc_type(haystack_lower: str) -> str:
    for needle, kind in _DOC_TYPE_RULES:
        if needle in haystack_lower:
            return kind
    return "other"


def _detect_year(name: str) -> int | None:
    m = _YEAR_RE.search(name)
    if m:
        return int(m.group(1))
    # Fall back to 2-digit suffix → assume 20YY for any value ≤ current-decade window.
    m2 = _SHORT_YEAR_RE.search(name)
    if m2:
        return 2000 + int(m2.group(1))
    return None


def _period_key(quarter: int | None, year: int | None) -> str | None:
    if year is None:
        return None
    if quarter is None:
        return f"FY{year}"
    return f"FY{year}-Q{quarter}"


def parse_source(path_or_name: str | Path) -> dict:
    """Derive structured metadata from a file path or filename.

    Returned keys (always present, may be None):
      quarter      — 1..4 or None
      year         — 4-digit int or None
      doc_type     — one of DOC_TYPES (never None; "other" when unknown)
      period_key   — "FY2024-Q3" / "FY2024" / None
      doc_key      — "{period_key}::{doc_type}" — useful as a coarse dedupe id
      quarters     — list[int] for multi-quarter docs (e.g. the FY2025
                     earnings-intelligence workbook covers Q1..Q4); omitted
                     for single-quarter docs.
    """
    raw = str(path_or_name)
    name = raw.replace("\\", "/")
    name_lower = name.lower()
    basename = name.rsplit("/", 1)[-1]

    quarter: int | None = None
    year: int | None = None
    quarters: list[int] | None = None

    qm = _QUARTER_YEAR_RE.search(basename)
    if qm:
        quarter = int(qm.group(1))
        year = int(qm.group(2))
    else:
        year = _detect_year(basename) or _detect_year(name)

    doc_type = _detect_doc_type(name_lower)

    # Special case: the FY2025 earnings-intelligence workbook spans Q1..Q4 in
    # a single file. We mark every quarter so a chronology filter on any of
    # them surfaces this file, while period_key stays informative.
    if doc_type == "earnings_intelligence" and "q1-q4" in name_lower:
        quarters = [1, 2, 3, 4]

    period_key = _period_key(quarter, year)
    if quarters and year:
        period_key = f"FY{year}-Q1..Q4"

    doc_key = f"{period_key}::{doc_type}" if period_key else None

    out: dict = {
        "quarter":    quarter,
        "year":       year,
        "doc_type":   doc_type,
        "period_key": period_key,
        "doc_key":    doc_key,
    }
    if quarters is not None:
        out["quarters"] = quarters

    if doc_type == "other" or year is None:
        logger.warning(
            f"[rag-meta] partial parse for {basename!r}: "
            f"doc_type={doc_type} year={year} quarter={quarter} — "
            f"rename the file to include Q[1-4]-YYYY for better chronology"
        )

    return out
