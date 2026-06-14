import logging
from typing import Optional
from app.agents._shared.utils import load_sample_data

logger = logging.getLogger("agents.tools.budget")

_DEFAULT_CATEGORIES = ["marketing", "ops", "hiring", "rnd", "reserves"]
_BENCHMARK_SPLIT = {
    "marketing": 0.35,
    "ops":       0.20,
    "hiring":    0.20,
    "rnd":       0.10,
    "reserves":  0.15,
}
_CATEGORY_NOTES = {
    "marketing": "Drives new customer acquisition — gated by LTV:CAC ≥ 3x.",
    "ops":       "Keeps unit economics positive — pay this first.",
    "hiring":    "Compounds over 6+ months; trim if runway < 12 mo.",
    "rnd":       "Bets on the next vertical; protect a floor when LTV is strong.",
    "reserves":  "Insurance against burn shocks — never zero.",
}

def allocate_budget(
    total_budget: float,
    current_split: Optional[dict] = None,
    constraints: Optional[dict] = None,
) -> dict:
    """
    Propose a fresh split across the standard categories.
    """
    data = load_sample_data()
    current = current_split or data.get("current_split") or _BENCHMARK_SPLIT
    constraints = constraints or {}

    cmin = constraints.get("min", {})
    cmax = constraints.get("max", {})
    frozen = set(constraints.get("freeze", []))

    proposed = {}
    for cat in _DEFAULT_CATEGORIES:
        if cat in frozen:
            proposed[cat] = current.get(cat, _BENCHMARK_SPLIT[cat])
        else:
            proposed[cat] = _BENCHMARK_SPLIT[cat]

    for cat, lo in cmin.items():
        if cat in proposed:
            proposed[cat] = max(proposed[cat], lo)
    for cat, hi in cmax.items():
        if cat in proposed:
            proposed[cat] = min(proposed[cat], hi)

    drift = 1.0 - sum(proposed.values())
    if abs(drift) > 1e-6:
        adjustable = [c for c in _DEFAULT_CATEGORIES if c not in frozen]
        if adjustable:
            per = drift / len(adjustable)
            for c in adjustable:
                proposed[c] = max(0.0, proposed[c] + per)

    rows = []
    for cat in _DEFAULT_CATEGORIES:
        cur = current.get(cat, 0.0)
        prop = proposed[cat]
        rows.append({
            "category":     cat,
            "current_pct":  round(cur * 100, 1),
            "proposed_pct": round(prop * 100, 1),
            "delta_pct":    round((prop - cur) * 100, 1),
            "amount":       round(prop * total_budget, 2),
            "reason":       _CATEGORY_NOTES[cat],
        })

    return {
        "total_budget": round(total_budget, 2),
        "constraints":  constraints,
        "rows":         rows,
    }
