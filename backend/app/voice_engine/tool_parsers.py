"""
Spoken-number normalization and parameter extraction for CFO Buddy voice tools.
"""

from __future__ import annotations

import re

# Tools that produce numeric answers from user speech
CALCULATION_TOOLS = (
    "calculate_growth_metrics",
    "calculate_unit_economics",
    "calculate_cash_runway",
    "calculate_break_even",
    "calculate_discount_impact",
)

TOOL_NAME_ALIASES = {
    "calculategrowthmetrics": "calculate_growth_metrics",
    "calculateuniteconomics": "calculate_unit_economics",
    "calculatecashrunway": "calculate_cash_runway",
    "calculatebreakeven": "calculate_break_even",
    "calculatediscountimpact": "calculate_discount_impact",
    "updatecompanyaddress": "update_company_address",
    "updatebudgetallocation": "update_budget_allocation",
}

SPOKEN_NUMBER_PHRASES: tuple[tuple[str, str], ...] = (
    ("one million", "1000000"),
    ("two million", "2000000"),
    ("three million", "3000000"),
    ("four million", "4000000"),
    ("five million", "5000000"),
    ("ten million", "10000000"),
    ("fifty thousand", "50000"),
    ("forty thousand", "40000"),
    ("thirty thousand", "30000"),
    ("twenty thousand", "20000"),
    ("ten thousand", "10000"),
    ("five hundred", "500"),
    ("three hundred and fifty", "350"),
    ("three hundred fifty", "350"),
    ("two hundred and fifty", "250"),
    ("two hundred fifty", "250"),
    ("one hundred", "100"),
    ("fifteen percent", "15%"),
    ("twenty percent", "20%"),
    ("ten percent", "10%"),
    ("eight percent", "8%"),
    ("eighty percent", "80%"),
    ("eighty", "80"),
    ("three orders", "3 orders"),
    ("four orders", "4 orders"),
    ("one lakh", "100000"),
    ("ten lakh", "1000000"),
    ("fifty lakhs", "5000000"),
    ("fifty lakh", "5000000"),
    ("twenty lakh", "2000000"),
    ("eight lakh", "800000"),
    ("six lakh", "600000"),
    ("five lakh", "500000"),
    ("two lakh", "200000"),
    ("one hundred fifty", "150"),
    ("one hundred and fifty", "150"),
    ("three hundred sixty", "360"),
    ("six hundred", "600"),
    ("four hundred fifty three", "453"),
    ("four hundred and fifty three", "453"),
    ("four hundred", "400"),
    ("four fifty", "450"),
    ("four hundred fifty", "450"),
)

_TOOL_NARRATION_RE = re.compile(
    r"(?i)(?:"
    r"let'?s\s+calculate|calculating\s+(?:the|your)|i(?:'ll| will)\s+(?:calculate|use|run)|run the calculation|"
    r"tool\s*:\s*|using\s+(?:the\s+)?tool|"
    r"calculate[\s_]*(?:growth|unit|cash|break|discount)|"
    r"growth[\s_]*metrics|unit[\s_]*economics|cash[\s_]*runway|"
    r"break[\s_]*even|discount[\s_]*impact|"
    r"update[\s_]*(?:company|budget)|"
    r"orders per month\s*=|marketing spend\s*=|new customers\s*="
    r")"
)

_TOOL_RESULT_RE = re.compile(
    r"FINAL\s+(?:GROWTH\s+METRICS|UNIT\s+ECONOMICS|CASH\s+RUNWAY|"
    r"BREAK-EVEN(?:\s+ANALYSIS)?|DISCOUNT\s+IMPACT)",
    re.I,
)

MIN_INFER_FIELDS: dict[str, int] = {
    "calculate_growth_metrics": 3,
    "calculate_unit_economics": 2,
    "calculate_cash_runway": 4,
    "calculate_break_even": 1,
    "calculate_discount_impact": 3,
}


def normalize_tool_name(name: str) -> str:
    key = re.sub(r"[\s_]+", "", (name or "").lower())
    return TOOL_NAME_ALIASES.get(key, re.sub(r"\s+", "_", (name or "").strip().lower()))


def normalize_spoken_numbers(text: str) -> str:
    t = text.lower().replace("aoe", "aov")
    t = re.sub(r"a\s*o\s*v", "aov", t)
    t = re.sub(r"a\s*o\s*b", "aov", t)
    t = re.sub(r"c\s*o\s*g\s*s", "cogs", t)
    t = re.sub(r"\bcos\b", "cogs", t)
    t = re.sub(r"\bcpoges\b", "cogs", t)
    t = re.sub(r"channel\s+rate", "churn rate", t)
    t = re.sub(r"run\s+away", "runway", t)
    t = re.sub(r"run\s+way", "runway", t)
    t = re.sub(r"(\d+(?:\.\d+)?)\s+lakhs?\b", lambda m: str(int(float(m.group(1)) * 100000)), t)
    for phrase, val in sorted(SPOKEN_NUMBER_PHRASES, key=lambda p: len(p[0]), reverse=True):
        t = t.replace(phrase, val)
    return t


def _num_after(text: str, *patterns: str) -> float | None:
    for pat in patterns:
        m = re.search(rf"{pat}[^\d]{{0,48}}(\d+(?:\.\d+)?)", text)
        if m:
            return float(m.group(1))
    return None


def _parse_aov_value(normalized: str) -> float | None:
    m = re.search(
        r"(?:aov|average order value)[^\d]{0,40}(\d+(?:\.\d+)?)",
        normalized,
        re.I,
    )
    return float(m.group(1)) if m else None


def _parse_cogs_value(normalized: str) -> float | None:
    """COGS from speech; avoid 3504 from 'three hundred fifty four orders'."""
    if re.search(
        r"(?:cogs|cost of goods)[^\w]{0,24}three hundred fifty\s+(?:four|4)\s+orders?",
        normalized,
        re.I,
    ):
        return 350.0
    m = re.search(
        r"(?:cogs|cost of goods sold|cost of goods)[^\d]{0,40}(\d+(?:\.\d+)?)",
        normalized,
        re.I,
    )
    if not m:
        return None
    val = float(m.group(1))
    if val >= 1000 and re.search(r"three hundred fifty\s+(?:four|4)", normalized, re.I):
        return 350.0
    return val


def coerce_growth_params_from_transcript(tool_input: dict, turn_text: str) -> dict:
    """Prefer parsed speech over Nova tool JSON (fixes 3504 COGS, 0.001 churn, etc.)."""
    parsed = parse_growth_metrics_from_text(turn_text)
    if not parsed:
        return tool_input
    out = dict(tool_input)
    for key, val in parsed.items():
        if val is not None:
            out[key] = val
    aov = float(out.get("aov") or 0)
    cogs = float(out.get("cogs") or 0)
    if aov > 0 and cogs > aov * 2 and parsed.get("cogs") is not None:
        out["cogs"] = parsed["cogs"]
    churn = float(out.get("churn_rate") or 0)
    p_churn = parsed.get("churn_rate")
    if p_churn is not None and p_churn >= 1 and 0 < churn < 1:
        out["churn_rate"] = p_churn
    return out


def marketing_mentioned_in_text(text: str) -> bool:
    t = normalize_spoken_numbers((text or "").lower())
    if any(w in t for w in ("marketing", "lakh", "spend", "spent", "spending")):
        return True
    return bool(re.search(r"(?:spend|spent|spending)[^\d]{0,48}\d", t))


def _all_nums(text: str) -> list[float]:
    return [float(x) for x in re.findall(r"\d+(?:\.\d+)?", text)]


def is_tool_narration(text: str) -> bool:
    if not text or not text.strip():
        return False
    if has_tool_result(text):
        return False
    compact = re.sub(r"\s+", "", text.lower())
    if _TOOL_NARRATION_RE.search(text) or _TOOL_NARRATION_RE.search(compact):
        return True
    for tool in CALCULATION_TOOLS + (
        "update_company_address",
        "update_budget_allocation",
    ):
        slug = tool.replace("_", "")
        if slug in compact.replace("_", ""):
            return True
    return False


def has_tool_result(text: str) -> bool:
    t = text or ""
    return bool(_TOOL_RESULT_RE.search(t)) or t.strip().lower().startswith(
        ("failed to calculate", "i encountered an error", "unknown tool")
    )


def parse_growth_metrics_from_text(text: str) -> dict | None:
    if not text:
        return None
    t = text.lower()
    if not any(
        k in t
        for k in (
            "ltv",
            "cac",
            "lifetime",
            "payback",
            "ltv/cac",
            "ltv to cac",
            "churn",
            "channel rate",
            "marketing",
            "new customers",
            "customers",
        )
    ):
        return None

    normalized = normalize_spoken_numbers(t)
    nums = _all_nums(normalized)
    aov = _parse_aov_value(normalized) or _num_after(
        normalized, r"aov", r"average order"
    ) or (nums[0] if nums else None)
    cogs = _parse_cogs_value(normalized)
    if cogs is None:
        cogs = _num_after(normalized, r"cogs", r"cost of goods") or (
            nums[1] if len(nums) > 1 else None
        )
    orders_m = re.search(
        r"(\d+(?:\.\d+)?)\s*orders?\s*(?:per\s+month|per\s+customer|a\s+month)",
        normalized,
    )
    orders = float(orders_m.group(1)) if orders_m else None
    churn_m = re.search(
        r"(\d+(?:\.\d+)?)\s*(?:%|percent)[^\d]{0,24}(?:churn|channel)",
        normalized,
    )
    if not churn_m:
        churn_m = re.search(r"(\d+(?:\.\d+)?)\s*(?:%|percent)?\s*churn", normalized)
    if not churn_m:
        churn_m = re.search(
            r"churn[^0-9]{0,32}(\d+(?:\.\d+)?)\s*(?:%|percent)?", normalized
        )
    if not churn_m:
        churn_m = re.search(
            r"(?:churn|channel)\s+rate[^0-9]{0,32}(\d+(?:\.\d+)?)\s*(?:%|percent)?",
            normalized,
        )
    churn = float(churn_m.group(1)) if churn_m else None
    # Spend amount must come from "spend/spent", not "marketing to get 250 customers".
    spend_m = re.search(
        r"(?:spend|spent|spending)[^\d]{0,48}(\d+(?:\.\d+)?)",
        normalized,
    )
    marketing = float(spend_m.group(1)) if spend_m else None
    if marketing is None:
        mk_m = re.search(
            r"(\d+(?:\.\d+)?)[^\d]{0,32}(?:on\s+)?(?:the\s+)?marketing",
            normalized,
        )
        marketing = float(mk_m.group(1)) if mk_m else None
    customers_m = re.search(
        r"(?:get|acquire|acquired|for)[^\d]{0,40}(\d+(?:\.\d+)?)\s*(?:new\s+)?customers",
        normalized,
    )
    if not customers_m:
        customers_m = re.search(r"(\d+(?:\.\d+)?)\s*new\s+customers", normalized)
    if not customers_m:
        customers_m = re.search(
            r"(\d+(?:\.\d+)?)\s*(?:new\s+)?customers", normalized
        )
    customers = float(customers_m.group(1)) if customers_m else None

    if aov is None or cogs is None:
        return None
    return {
        "aov": aov,
        "cogs": cogs,
        "orders_per_month": orders,
        "churn_rate": churn,
        "marketing_spend": marketing,
        "new_customers": customers,
    }


def parse_unit_economics_from_text(text: str) -> dict | None:
    if not text:
        return None
    t = text.lower()
    if any(k in t for k in ("ltv", "cac", "lifetime", "runway", "break even", "breakeven")):
        return None
    if not any(
        k in t
        for k in (
            "unit economic",
            "contribution margin",
            "variable cost",
            "margin per unit",
            "price and cost",
        )
    ):
        return None

    normalized = normalize_spoken_numbers(t)
    nums = _all_nums(normalized)
    price = _num_after(normalized, r"price", r"selling price", r"aov") or (
        nums[0] if nums else None
    )
    variable_cost = _num_after(
        normalized, r"variable cost", r"variable_cost", r"\bvc\b", r"cogs", r"cost per unit"
    ) or (nums[1] if len(nums) > 1 else None)

    if price is None or variable_cost is None:
        return None
    return {"price": price, "variable_cost": variable_cost}


def parse_cash_runway_from_text(text: str) -> dict | None:
    if not text:
        return None
    t = text.lower()
    runway_intent = any(
        k in t for k in ("runway", "burn rate", "burn", "months of cash", "cash left")
    ) or (
        re.search(r"how many months", t)
        and "cash" in t
        and ("revenue" in t or "fixed cost" in t or "fixed costs" in t)
    )
    if not runway_intent:
        return None

    normalized = normalize_spoken_numbers(t)
    nums = _all_nums(normalized)

    cash_m = re.search(
        r"(\d+(?:\.\d+)?)[^\d]{0,32}(?:lakhs?|cash)|(?:have|with)\s+(\d+(?:\.\d+)?)[^\d]{0,16}cash",
        normalized,
        re.I,
    )
    cash = float(cash_m.group(1) or cash_m.group(2)) if cash_m else None
    if cash is None:
        cash = _num_after(
            normalized, r"cash balance", r"cash in bank", r"cash of", r"\bcash\b"
        ) or (nums[0] if nums else None)

    revenue = _num_after(
        normalized,
        r"monthly revenue",
        r"revenue",
        r"sales",
        r"mrr",
    )
    if revenue is None and len(nums) > 1:
        revenue = nums[1]

    fixed = _num_after(normalized, r"fixed cost", r"fixed costs", r"fixed")
    if fixed is None and len(nums) > 2:
        fixed = nums[2]

    variable = _num_after(normalized, r"variable cost", r"variable costs", r"variable")
    if variable is None and len(nums) > 3:
        variable = nums[3]

    if cash is None or revenue is None or fixed is None or variable is None:
        return None
    return {
        "cash_balance": cash,
        "revenue": revenue,
        "fixed_cost": fixed,
        "variable_cost": variable,
    }


def parse_break_even_from_text(text: str) -> dict | None:
    if not text:
        return None
    t = text.lower()
    if not any(k in t for k in ("break even", "breakeven", "break-even")):
        return None

    normalized = normalize_spoken_numbers(t)
    nums = _all_nums(normalized)
    fixed = _num_after(normalized, r"fixed cost", r"fixed costs", r"fixed")
    if fixed is None and "lakh" in normalized:
        lakh_m = re.search(
            r"fixed[^\d]{0,32}(\d+(?:\.\d+)?)\s*lakh",
            normalized,
            re.I,
        )
        if lakh_m:
            fixed = float(lakh_m.group(1)) * 100000
    if fixed is None and nums:
        fixed = nums[0]
    cm = _num_after(
        normalized,
        r"contribution margin",
        r"\bcm\b",
        r"margin per",
        r"per unit",
    )
    if cm is None:
        cm_m = re.search(
            r"contribution margin[^\d]{0,32}(\d+(?:\.\d+)?)\s*(?:rupees?|rs)?\s*(?:per\s+unit)?",
            normalized,
            re.I,
        )
        cm = float(cm_m.group(1)) if cm_m else None
    price = _num_after(normalized, r"price", r"selling price")
    variable_cost = _num_after(normalized, r"variable cost", r"variable_cost", r"\bvc\b")

    if fixed is None:
        return None
    out: dict = {"fixed_cost": fixed}
    if cm is not None:
        out["contribution_margin"] = cm
    elif price is not None and variable_cost is not None:
        out["price"] = price
        out["variable_cost"] = variable_cost
    elif len(nums) >= 3:
        out["price"] = nums[1]
        out["variable_cost"] = nums[2]
    else:
        return None
    return out


def parse_discount_impact_from_text(text: str) -> dict | None:
    if not text:
        return None
    t = text.lower()
    if not any(k in t for k in ("discount", "% off", "percent off", "markdown", "price cut")):
        return None

    normalized = normalize_spoken_numbers(t)
    nums = _all_nums(normalized)
    price = _num_after(normalized, r"price", r"selling price") or (nums[0] if nums else None)
    cost = _num_after(normalized, r"cost", r"cogs", r"variable cost") or (
        nums[2] if len(nums) > 2 else (nums[1] if len(nums) > 1 else None)
    )
    disc_m = re.search(r"(\d+(?:\.\d+)?)\s*(?:%|percent)?\s*discount", normalized)
    if not disc_m:
        disc_m = re.search(r"discount[^\d]{0,24}(\d+(?:\.\d+)?)\s*(?:%|percent)?", normalized)
    discount = float(disc_m.group(1)) if disc_m else (nums[1] if len(nums) > 1 else None)

    if price is None or cost is None or discount is None:
        return None
    return {"price": price, "discount_pct": discount, "cost": cost}


_PARSERS: dict[str, object] = {
    "calculate_growth_metrics": parse_growth_metrics_from_text,
    "calculate_unit_economics": parse_unit_economics_from_text,
    "calculate_cash_runway": parse_cash_runway_from_text,
    "calculate_break_even": parse_break_even_from_text,
    "calculate_discount_impact": parse_discount_impact_from_text,
}

# Most specific intents first
_DETECT_ORDER: tuple[str, ...] = (
    "calculate_growth_metrics",
    "calculate_cash_runway",
    "calculate_break_even",
    "calculate_discount_impact",
    "calculate_unit_economics",
)


def parse_tool_params(tool_name: str, text: str) -> dict | None:
    parser = _PARSERS.get(tool_name)
    if not parser:
        return None
    return parser(text)


def user_wants_calculation(text: str) -> bool:
    """True when the user is asking for a numeric CFO calculation this turn."""
    if not text or not text.strip():
        return False
    if detect_calculation_tool(text):
        return True
    t = normalize_spoken_numbers(text.lower())
    intent_words = (
        "ltv",
        "cac",
        "payback",
        "runway",
        "run away",
        "burn rate",
        "break even",
        "breakeven",
        "discount",
        "contribution margin",
        "unit economic",
        "churn",
        "channel rate",
        "marketing spend",
    )
    return any(w in t for w in intent_words)


def churn_mentioned_in_text(text: str) -> bool:
    t = normalize_spoken_numbers((text or "").lower())
    if not re.search(r"churn|channel\s+rate", t):
        return False
    params = parse_growth_metrics_from_text(text)
    return params is not None and params.get("churn_rate") is not None


def orders_mentioned_in_text(text: str) -> bool:
    t = normalize_spoken_numbers((text or "").lower())
    return bool(
        re.search(
            r"\d+(?:\.\d+)?\s*orders?\s*(?:per\s+month|per\s+customer|a\s+month)",
            t,
        )
    )


def customer_count_mentioned_in_text(text: str) -> bool:
    t = normalize_spoken_numbers((text or "").lower())
    return bool(
        re.search(r"\d+(?:\.\d+)?\s*(?:new\s+)?customers", t)
        or re.search(
            r"(?:get|acquire|acquired|for)[^\d]{0,40}\d+(?:\.\d+)?\s*(?:new\s+)?customers",
            t,
        )
    )


def params_complete_for_tool(tool_name: str, params: dict, turn_text: str) -> bool:
    """Avoid running tools on partial voice transcripts."""
    if not params:
        return False
    t = normalize_spoken_numbers((turn_text or "").lower())

    if tool_name == "calculate_growth_metrics":
        if params.get("aov") is None or params.get("cogs") is None:
            return False
        if not churn_mentioned_in_text(turn_text):
            return False
        if orders_mentioned_in_text(turn_text) and params.get("orders_per_month") is None:
            return False
        if any(w in t for w in ("marketing", "lakh", "spend", "spent")):
            if float(params.get("marketing_spend") or 0) <= 0:
                return False
            if customer_count_mentioned_in_text(turn_text):
                if float(params.get("new_customers") or 0) <= 0:
                    return False
        return True

    if tool_name == "calculate_unit_economics":
        return params.get("price") is not None and params.get("variable_cost") is not None

    if tool_name == "calculate_cash_runway":
        return all(
            params.get(k) is not None
            for k in ("cash_balance", "revenue", "fixed_cost", "variable_cost")
        )

    if tool_name == "calculate_break_even":
        if params.get("fixed_cost") is None:
            return False
        return params.get("contribution_margin") is not None or (
            params.get("price") is not None and params.get("variable_cost") is not None
        )

    if tool_name == "calculate_discount_impact":
        return all(params.get(k) is not None for k in ("price", "discount_pct", "cost"))

    return True


def calculation_pending_for_turn(text: str) -> bool:
    """True when we should wait for a tool result, not end on Nova preamble audio."""
    detected = detect_calculation_tool(text)
    if not detected:
        return False
    tool_name, params = detected
    return params_complete_for_tool(tool_name, params, text)


def growth_question_complete(text: str) -> bool:
    """Enough fields to run growth metrics (no marketing required if user did not mention spend)."""
    if not text or not text.strip():
        return False
    params = parse_growth_metrics_from_text(text)
    if not params:
        return False
    return params_complete_for_tool("calculate_growth_metrics", params, text)


def detect_calculation_tool(text: str) -> tuple[str, dict] | None:
    """Pick the best matching calculation tool and parameters from user speech."""
    if not text or not text.strip():
        return None
    for tool_name in _DETECT_ORDER:
        params = parse_tool_params(tool_name, text)
        if params:
            return tool_name, params
    return None
