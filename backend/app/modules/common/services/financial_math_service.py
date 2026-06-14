from __future__ import annotations

import re
from typing import Any, Dict, List


class FinancialMathService:
    """Pure financial calculation and parameter extraction methods."""

    def extract_growth_parameters(self, text: str) -> Dict[str, Any]:
        """Extract all 5 growth metrics from natural language text using regex."""
        # Supported currency markers
        currency_rx = r"(?:\$|INR|₹|SGD|RM|MYR|PHP|THB|VND|IDR|€|£|HKD)"
        
        # Patterns for different metrics - supporting multiple currencies and formats
        patterns = {
            "aov": [fr"aov\s*(?:is|of|are)?\s*{currency_rx}?\s*(\d[\d,]*(?:\.\d+)?)", fr"{currency_rx}?\s*(\d[\d,]*(?:\.\d+)?)\s*aov"],
            "cogs": [fr"cogs\s*(?:is|of|are)?\s*{currency_rx}?\s*(\d[\d,]*(?:\.\d+)?)", fr"{currency_rx}?\s*(\d[\d,]*(?:\.\d+)?)\s*cogs"],
            "churn_rate": [r"churn\s*(?:rate|is|of|are)?\s*(?:rate|is|of|are)?\s*(\d[\d,]*(?:\.\d+)?)\s*%?", r"(\d[\d,]*(?:\.\d+)?)\s*%?\s*churn"],
            "marketing_spend": [fr"(?:spent|spend|marketing|cost)\s*(?:is|of|are)?\s*{currency_rx}?\s*(\d[\d,]*(?:\.\d+)?)", fr"{currency_rx}?\s*(\d[\d,]*(?:\.\d+)?)\s*(?:spent|spend|marketing|cost)"],
            "cac": [fr"cac\s*(?:is|of|are)?\s*{currency_rx}?\s*(\d[\d,]*(?:\.\d+)?)", fr"{currency_rx}?\s*(\d[\d,]*(?:\.\d+)?)\s*cac"],
            "new_customers": [r"(\d[\d,]*)\s*(?:new\s*)?customers", r"(?:got|acquired)\s*(\d[\d,]*)\s*customers"],
            "fixed_cost": [fr"(?:fixed\s*costs?|fixt\s*costs?)\s*(?:is|of|are)?\s*{currency_rx}?\s*(\d[\d,]*(?:\.\d+)?)", fr"{currency_rx}?\s*(\d[\d,]*(?:\.\d+)?)\s*(?:fixed\s*costs?|fixt\s*costs?)"],
            "variable_cost": [fr"variable\s*costs?\s*(?:is|of|are)?\s*{currency_rx}?\s*(\d[\d,]*(?:\.\d+)?)", fr"{currency_rx}?\s*(\d[\d,]*(?:\.\d+)?)\s*variable\s*costs?"],
            "price": [fr"price\s*(?:is|of|are)?\s*{currency_rx}?\s*(\d[\d,]*(?:\.\d+)?)", fr"{currency_rx}?\s*(\d[\d,]*(?:\.\d+)?)\s*price"],
            "revenue": [fr"revenue\s*(?:is|of|are)?\s*{currency_rx}?\s*(\d[\d,]*(?:\.\d+)?)", fr"{currency_rx}?\s*(\d[\d,]*(?:\.\d+)?)\s*revenue"],
            "burn_rate": [fr"burn\s*rate\s*(?:is|of|are)?\s*{currency_rx}?\s*(\d[\d,]*(?:\.\d+)?)", fr"{currency_rx}?\s*(\d[\d,]*(?:\.\d+)?)\s*burn\s*rate"],
            "cash_balance": [r"(\d[\d,]*(?:\.\d+)?)\s*(?:in\s*)?cash", fr"(?:cash|balance|funds)\s*(?:is|of|are)?\s*{currency_rx}?\s*(\d[\d,]*(?:\.\d+)?)"],
            "frequency": [r"(\d+(?:\.\d+)?)\s*(?:orders?|times)\s*per month", r"frequency\s*(?:is|of|are)?\s*(\d+(?:\.\d+)?)"]
        }
        
        results = {}
        detected_curr = None
        # Detect currency
        curr_match = re.search(currency_rx, text, re.IGNORECASE)
        if curr_match:
            detected_curr = curr_match.group(0)

        for key, regexes in patterns.items():
            val = None
            for reg in regexes:
                match = re.search(reg, text, re.IGNORECASE)
                if match:
                    try:
                        val = float(match.group(1).replace(",", ""))
                        break
                    except:
                        continue
            results[key] = val
        
        # DEFAULT: If no currency is detected, use INR instead of $
        results["currency_symbol"] = detected_curr or "INR "

        # Handle relative modifications (double, triple, cut by X%)
        text_lower = text.lower()
        if "double" in text_lower or "2x" in text_lower:
            results["marketing_multiplier"] = 2.0
        elif "triple" in text_lower or "3x" in text_lower:
            results["marketing_multiplier"] = 3.0
            
        # New: Extract CAC/Marketing increase percentage
        inc_match = re.search(r"(?:marketing|cac)\s*(?:increased|increase|up)\s*by\s*(\d+)%", text_lower)
        if inc_match:
            results["marketing_increase_pct"] = float(inc_match.group(1)) / 100.0

        # Raw number extraction for positional input
        raw_numbers = re.findall(r"(?<![a-zA-Z0-9.,])(\d[\d,]*(?:\.\d+)?)(?![a-zA-Z0-9])", text)
        results["raw_numbers"] = []
        for n in raw_numbers:
            try:
                results["raw_numbers"].append(float(n.replace(",", "")))
            except:
                continue

        return results

    def calculate_growth_metrics(
        self,
        aov: float,
        cogs: float,
        churn_rate: float,
        marketing_spend: float,
        new_customers: float,
        frequency: float = 1.0,
        cac: float | None = None
    ) -> Dict[str, Any]:
        """Core business logic for growth metrics calculation."""
        gross_profit = aov - cogs
        gross_margin_pct = (gross_profit / aov * 100) if aov > 0 else 0
        
        if cac is None:
            cac = (marketing_spend / new_customers) if new_customers > 0 else 0
        
        churn_decimal = churn_rate / 100 if churn_rate > 0 else 0.01
        monthly_profit_per_customer = (aov - cogs) * frequency
        ltv = monthly_profit_per_customer / churn_decimal
        
        payback_period = (cac / monthly_profit_per_customer) if monthly_profit_per_customer > 0 else 0
        
        ltv_cac_ratio = (ltv / cac) if cac > 0 else 0
        
        status = "HEALTHY" if ltv_cac_ratio >= 3 else "WARNING"
        if payback_period < 6:
            payback_status = "Excellent - recovered in under 6 months"
        elif payback_period < 12:
            payback_status = "Good - recovered within a year"
        else:
            payback_status = "High - taking over a year to recover acquisition cost"

        return {
            "gross_margin_pct": round(gross_margin_pct, 2),
            "cac": round(cac, 2),
            "ltv": round(ltv, 2),
            "payback_period_months": round(payback_period, 2),
            "ltv_cac_ratio": round(ltv_cac_ratio, 2),
            "status": status,
            "status_message": f"{status} - LTV:CAC is {round(ltv_cac_ratio, 1)}x. Payback is {payback_status}."
        }

    def calculate_unit_economics(
        self, price: float, variable_cost: float
    ) -> Dict[str, float]:
        cm = price - variable_cost
        cm_percent = (cm / price) * 100 if price else 0.0
        return {
            "contribution_margin": round(cm, 2),
            "cm_percent": round(cm_percent, 2),
        }

    def calculate_cash_runway(
        self,
        cash_balance: float,
        revenue: float,
        fixed_cost: float,
        variable_cost: float,
    ) -> Dict[str, float]:
        burn_rate = fixed_cost + variable_cost - revenue
        runway = cash_balance / burn_rate if burn_rate > 0 else float("inf")
        return {
            "burn_rate": round(burn_rate, 2),
            "runway_months": round(runway, 2) if runway != float("inf") else runway,
        }

    def calculate_break_even(
        self, fixed_cost: float, contribution_margin: float
    ) -> Dict[str, float]:
        break_even_orders = (
            fixed_cost / contribution_margin if contribution_margin > 0 else 0.0
        )
        return {"break_even_orders": round(break_even_orders, 2)}

    def calculate_discount_impact(
        self, price: float, discount_pct: float, cost: float
    ) -> Dict[str, float]:
        new_price = price * (1 - discount_pct)
        new_cm = new_price - cost
        return {
            "new_price": round(new_price, 2),
            "new_cm": round(new_cm, 2),
        }

    def calculate_ltv(
        self, avg_revenue_per_month: float, avg_lifetime_months: float
    ) -> Dict[str, float]:
        """Calculate Customer Lifetime Value.

        Formula: LTV = avg_revenue_per_month × avg_lifetime_months
        """
        ltv = avg_revenue_per_month * avg_lifetime_months
        return {
            "avg_revenue_per_month": round(avg_revenue_per_month, 2),
            "avg_lifetime_months": round(avg_lifetime_months, 2),
            "ltv": round(ltv, 2),
        }

    def calculate_churn_rate(
        self, customers_lost: float, customers_start: float
    ) -> Dict[str, float]:
        """Calculate Monthly Churn Rate.

        Formula: churn_rate = (customers_lost / customers_start) × 100
        """
        churn_rate = (customers_lost / customers_start * 100) if customers_start > 0 else 0.0
        return {
            "customers_lost": round(customers_lost, 2),
            "customers_start": round(customers_start, 2),
            "churn_rate_pct": round(churn_rate, 2),
        }

    def calculate_net_ltv(
        self, ltv: float, cac: float
    ) -> Dict[str, float]:
        """Calculate Net LTV (LTV minus acquisition cost).

        Formula: net_ltv = ltv - cac
        """
        net_ltv = ltv - cac
        ltv_cac_ratio = (ltv / cac) if cac > 0 else 0.0
        return {
            "ltv": round(ltv, 2),
            "cac": round(cac, 2),
            "net_ltv": round(net_ltv, 2),
            "ltv_cac_ratio": round(ltv_cac_ratio, 2),
        }

    def calculate_payback_period(
        self, cac: float, monthly_revenue: float, cm_percent: float
    ) -> Dict[str, float]:
        """Calculate CAC Payback Period in months.

        Formula: payback = cac / (monthly_revenue × cm_percent / 100)
        """
        monthly_contribution = monthly_revenue * (cm_percent / 100)
        payback = (cac / monthly_contribution) if monthly_contribution > 0 else 0.0
        return {
            "cac": round(cac, 2),
            "monthly_contribution": round(monthly_contribution, 2),
            "payback_months": round(payback, 2),
        }

    def calculate_segmented_unit_economics(
        self, segments: Dict[str, Dict[str, float]]
    ) -> Dict[str, Any]:
        """Calculate unit economics per segment.

        Each segment dict should have 'aov' and 'variable_cost'.
        Returns per-segment CM and overall blended CM.
        """
        results: Dict[str, Any] = {}
        total_cm = 0.0
        total_revenue = 0.0
        count = 0

        for name, data in segments.items():
            aov = data.get("aov", 0.0)
            vc = data.get("variable_cost", 0.0)
            cm = aov - vc
            cm_pct = (cm / aov * 100) if aov > 0 else 0.0
            results[name] = {
                "aov": round(aov, 2),
                "variable_cost": round(vc, 2),
                "cm_per_order": round(cm, 2),
                "cm_percent": round(cm_pct, 2),
            }
            total_cm += cm
            total_revenue += aov
            count += 1

        blended_cm = (total_cm / count) if count > 0 else 0.0
        blended_pct = (total_cm / total_revenue * 100) if total_revenue > 0 else 0.0
        results["blended"] = {
            "avg_cm_per_order": round(blended_cm, 2),
            "blended_cm_percent": round(blended_pct, 2),
        }
        return results

    def simulate_scenario(
        self,
        price: float,
        cost: float,
        orders: float,
        growth_rate: float,
    ) -> Dict[str, float]:
        new_orders = orders * (1 + growth_rate)
        revenue = new_orders * price
        total_cost = new_orders * cost
        return {
            "new_orders": round(new_orders, 2),
            "revenue": round(revenue, 2),
            "cost": round(total_cost, 2),
            "profit": round(revenue - total_cost, 2),
        }
