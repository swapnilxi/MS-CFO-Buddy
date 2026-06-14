import logging
import re
from typing import Optional
from app.agents._shared.utils import load_sample_data
from app.tools.runway import compute_burn_and_runway

logger = logging.getLogger("agents.tools.scenarios")

_DEFAULT_SCENARIOS = [
    {"label": "Conservative", "burn_multiplier": 0.85, "note": "Trim discretionary; defer 2 hires"},
    {"label": "Base",         "burn_multiplier": 1.00, "note": "Hold today's spend"},
    {"label": "Aggressive",   "burn_multiplier": 1.20, "note": "Front-load marketing and hiring"},
]

_SCENARIO_KEYWORDS = {
    "Conservative": [
        "defer", "pause", "freeze", "trim", "cut", "reduce",
        "discretionary", "save", "delay", "slow down", "hold off",
    ],
    "Base": [
        "on plan", "on schedule", "hold", "ship", "maintain",
        "continue", "current plan", "as planned",
    ],
    "Aggressive": [
        "front-load", "rollout", "launch", "scale", "expand",
        "pilot", "playbook", "increase", "accelerate", "step up",
    ],
}

def _clean_sentence(text: str, max_len: int = 160) -> str:
    s = re.sub(r"\s+", " ", (text or "")).strip()
    if len(s) <= max_len:
        return s
    cut = s[:max_len].rsplit(" ", 1)[0]
    return (cut or s[:max_len]).rstrip(",;:.") + "…"

def _note_from_rag(label: str, hits: list[dict], fallback: str) -> tuple[str, Optional[str]]:
    if not hits:
        return fallback, None
    keywords = _SCENARIO_KEYWORDS.get(label) or []
    if not keywords:
        return fallback, None

    best = None
    best_score = 0
    best_dist = float("inf")
    for h in hits:
        text = (h.get("snippet") or h.get("content") or "").lower()
        if not text:
            continue
        score = sum(1 for kw in keywords if kw.lower() in text)
        if score == 0:
            continue
        dist = float(h.get("distance") or 1e9)
        if score > best_score or (score == best_score and dist < best_dist):
            best_score = score
            best_dist = dist
            best = h
    if best is None:
        return fallback, None

    snippet = (best.get("snippet") or best.get("content") or "").strip()
    source = (best.get("source") or "").strip() or None

    sentences = re.split(r"(?<=[.!?])\s+", snippet)
    for kw in keywords:
        for s in sentences:
            if kw.lower() in s.lower() and len(s.strip()) >= 20:
                return _clean_sentence(s, max_len=160), source

    return _clean_sentence(snippet, max_len=160), source

def _load_scenarios_config() -> tuple[list[dict], Optional[int]]:
    try:
        data = load_sample_data() or {}
    except Exception:
        return list(_DEFAULT_SCENARIOS), None

    cfg = data.get("scenarios_config") or {}
    raw = cfg.get("scenarios") or []
    if not isinstance(raw, list) or not raw:
        return list(_DEFAULT_SCENARIOS), None

    cleaned: list[dict] = []
    for row in raw:
        if not isinstance(row, dict):
            continue
        try:
            mult = float(row.get("burn_multiplier", 1.0))
        except (TypeError, ValueError):
            mult = 1.0
        cleaned.append({
            "label": str(row.get("label") or "Scenario"),
            "burn_multiplier": mult,
            "note": str(row.get("note") or ""),
        })
    if not cleaned:
        return list(_DEFAULT_SCENARIOS), None

    default_target = cfg.get("default_target_runway_months")
    try:
        default_target = int(default_target) if default_target is not None else None
    except (TypeError, ValueError):
        default_target = None
    return cleaned, default_target

def scenario_model(
    cash: Optional[float] = None,
    burn: Optional[float] = None,
    target_runway_months: Optional[int] = None,
    scenarios: Optional[list[dict]] = None,
    rag_hits: Optional[list[dict]] = None,
) -> dict:
    if cash is None or burn is None:
        snap = compute_burn_and_runway()
        cash = cash if cash is not None else snap["cash_in_bank"]
        burn = burn if burn is not None else snap["monthly_burn"]

    cash = float(cash)
    burn = float(burn)

    if scenarios is None:
        scenarios, config_default_target = _load_scenarios_config()
    else:
        config_default_target = None
    if target_runway_months is None:
        target_runway_months = config_default_target or 18

    hits = list(rag_hits or [])
    rag_used = 0
    sources_cited: list[str] = []

    rows = []
    for s in scenarios:
        mult = float(s.get("burn_multiplier", 1.0))
        b = burn * mult
        # burn may be stored as a negative cash-flow value; abs() ensures
        # runway is always positive months.
        b_abs = abs(b) if b != 0 else 0
        r = cash / b_abs if b_abs > 0 else None

        label = str(s.get("label") or "Scenario")
        json_note = str(s.get("note") or "")
        note = json_note
        rag_source = None

        rows.append({
            "label": label,
            "burn":  round(b, 2),
            "runway_mo": round(r, 1) if r else None,
            "end_cash":  round(max(cash - b * target_runway_months, 0), 2),
            "note": note,
            "note_source": rag_source,
            "meets_target": (r is not None and r >= target_runway_months),
        })

    if hits:
        logger.info(
            f"[scenario_model] {rag_used}/{len(rows)} notes grounded in RAG"
            f" (hits={len(hits)}, sources={sorted(set(sources_cited)) or 'none'})"
        )

    safe_burn = cash / target_runway_months if target_runway_months > 0 else 0

    return {
        "cash": round(cash, 2),
        "current_burn": round(burn, 2),
        "target_runway_months": target_runway_months,
        "burn_ceiling_for_target": round(safe_burn, 2),
        "rows": rows,
        "rag_hits_used": rag_used,
    }
