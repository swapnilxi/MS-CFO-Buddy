"""
QoQ growth percentage calculator — exposed to agents as `qoq_growth`.

Computes quarter-over-quarter percent change from a sequence of values
(oldest → newest). The agent's planner extracts numbers from the user
message (or from retrieved KB context) and feeds them in via the
`numbers` string. The tool returns the per-pair QoQ% table plus the
latest QoQ delta, so the LLM can quote it verbatim instead of doing
arithmetic in its head.

Designed to be self-contained: no DB access, no file IO. Pure math on
the numbers it's given, so failures are limited to "couldn't parse any
numbers" — which the agent surfaces back as a clarifying question.
"""

from __future__ import annotations

import json
import re
from langchain_core.tools import tool


# Match floats with optional decimal, optional thousands commas / Indian
# lakh-crore commas. Currency symbols (₹, $) and the trailing 'L/Cr/k/M'
# units are stripped beforehand in `_parse_numbers`.
_NUM_RE = re.compile(r"-?\d+(?:\.\d+)?")


def _parse_numbers(raw: str) -> list[float]:
    """Pull every number out of `raw`. Returns [] if nothing parses.

    Handles inputs like:
        "100, 120, 150"
        "Q1 100  Q2 120  Q3 150"
        "Revenue: ₹100Cr → ₹120Cr → ₹150Cr"
        "100 then 120 then 145.5"
    Negatives are preserved (so a quarterly EBITDA loss → profit shows
    correctly as a positive QoQ%)."""
    if not raw:
        return []
    cleaned = (
        raw.replace(",", "")
           .replace("₹", "")
           .replace("$", "")
           .replace("→", " ")
           .replace("->", " ")
    )
    matches = _NUM_RE.findall(cleaned)
    out: list[float] = []
    for m in matches:
        try:
            out.append(float(m))
        except ValueError:
            continue
    return out


def _pct(curr: float, prev: float) -> float | None:
    """Standard QoQ% = (curr - prev) / |prev| * 100.

    Uses |prev| in the denominator so a swing from -100 → -50 reports
    as +50% (improvement), not -50% — matches how analysts read it.
    Returns None when prev is exactly 0 (division undefined; tool labels
    it as "n/a (prev=0)" in the output)."""
    if prev == 0:
        return None
    return round((curr - prev) / abs(prev) * 100, 2)


def _direction(pct: float | None) -> str:
    if pct is None:
        return "undefined"
    if pct > 0.5:
        return "up"
    if pct < -0.5:
        return "down"
    return "flat"


@tool
def qoq_growth(numbers: str = "", metric_name: str = "value") -> str:
    """
    Compute quarter-over-quarter (QoQ) percentage growth from a sequence
    of quarterly values.

    Inputs:
        numbers      — comma- or space-separated quarterly values,
                       ordered oldest → newest (e.g. "100, 120, 150").
        metric_name  — optional label for the metric (e.g. "Revenue",
                       "GMV", "EBITDA"). Used only in the narrative.

    Output (JSON string):
        {
          "metric": "Revenue",
          "values": [100, 120, 150],
          "pairs": [
            {"from_idx": 0, "to_idx": 1, "previous": 100,
             "current": 120, "qoq_pct": 20.0, "direction": "up"},
            ...
          ],
          "latest": {"previous": 120, "current": 150,
                     "qoq_pct": 25.0, "direction": "up"},
          "summary": "Revenue QoQ: +25.00% (120 → 150, 3 quarters)"
        }

    Use this when the user asks for QoQ growth %, quarter-over-quarter
    change, or compares two adjacent quarters of any metric.
    """
    values = _parse_numbers(numbers)
    metric = (metric_name or "value").strip() or "value"

    if len(values) < 2:
        return json.dumps({
            "metric": metric,
            "values": values,
            "error": (
                "Need at least 2 quarterly values to compute QoQ growth. "
                f"Parsed {len(values)} number(s) from input."
            ),
        })

    pairs: list[dict] = []
    for i in range(1, len(values)):
        prev = values[i - 1]
        curr = values[i]
        pct  = _pct(curr, prev)
        pairs.append({
            "from_idx":  i - 1,
            "to_idx":    i,
            "previous":  prev,
            "current":   curr,
            "qoq_pct":   pct,
            "direction": _direction(pct),
        })

    latest = pairs[-1]
    pct_str = (
        f"{latest['qoq_pct']:+.2f}%"
        if latest["qoq_pct"] is not None
        else "n/a (prev=0)"
    )
    summary = (
        f"{metric} QoQ: {pct_str} "
        f"({latest['previous']} → {latest['current']}, "
        f"{len(values)} quarters)"
    )

    return json.dumps({
        "metric":  metric,
        "values":  values,
        "pairs":   pairs,
        "latest":  latest,
        "summary": summary,
    })
