// @ts-nocheck
/**
 * Skill catalog — fallback used when /skills is not yet exposed by the backend.
 *
 * Each entry mirrors one capability the CFO Buddy has (the Python `@tool`
 * functions under backend/tools/ + the signal computers under backend/signals/).
 * Backend can later expose GET /skills and override this list at runtime.
 */

export type SkillCategory =
  | "analysis" | "forecasting" | "scenarios" | "operations" | "signals";

export type Skill = {
  id: string;
  name: string;
  category: SkillCategory;
  icon: string;
  source: "tool" | "signal";
  backend: string;             // python path (informational)
  description: string;
  inputs: string[];
  outputs: string[];
  agents: string[];            // agents that invoke this skill
  example: string;
};

export const SKILL_CATEGORIES: Record<SkillCategory, { label: string; color: string; icon: string }> = {
  analysis:    { label: "Financial Analysis", color: "#0078D4", icon: "barChart" },
  forecasting: { label: "Forecasting & Risk", color: "#107C10", icon: "compass" },
  scenarios:   { label: "What-Ifs & Scenarios", color: "#D13438", icon: "puzzle" },
  operations:  { label: "Operations Pulse",    color: "#FFB900", icon: "gear" },
  signals:     { label: "Live Signals",        color: "#5B5FC7", icon: "satellite" },
};

export const FALLBACK_SKILLS: Skill[] = [
  /* ────── Financial Analysis ────── */
  {
    id: "calc_growth_metrics",
    name: "Growth Metrics",
    category: "analysis",
    icon: "trendingUp",
    source: "tool",
    backend: "backend/tools/metrics.py::calculate_growth_metrics",
    description: "Computes LTV, gross margin, CAC, CAC-payback and churn from raw AOV + cohort data.",
    inputs: ["arpu", "cogs", "seats/mo", "churn %", "marketing $", "new customers"],
    outputs: ["LTV", "CAC", "Net LTV", "Payback (mo)", "Gross Margin %"],
    agents: ["growth_analyst", "ai_finance_agent"],
    example: "Calculate LTV and CAC from last month's numbers.",
  },
  {
    id: "unit_economics_quality",
    name: "Unit Economics Quality",
    category: "analysis",
    icon: "chart",
    source: "tool",
    backend: "backend/tools/unit_economics_quality.py",
    description: "Decomposes every deal into CM1 / CM2 / CM3 layers and grades the contribution stack.",
    inputs: ["ARPU", "discount %", "COGS", "cloud cost", "platform fee", "overhead"],
    outputs: ["CM1 / CM2 / CM3", "quality grade A–F"],
    agents: ["unit_economics", "growth_analyst"],
    example: "Grade our unit economics this quarter.",
  },
  {
    id: "pulse_dashboard",
    name: "Pulse Dashboard",
    category: "analysis",
    icon: "heartPulse",
    source: "tool",
    backend: "backend/tools/pulse_dashboard.py",
    description: "One-shot health read-out: margins, runway, signals, key deltas — for daily standup.",
    inputs: ["revenue", "expenses", "cash balance"],
    outputs: ["green/amber/red signals", "narrative summary"],
    agents: ["cashflow_sentinel", "ai_finance_agent"],
    example: "Give me today's pulse.",
  },

  /* ────── Forecasting & Risk ────── */
  {
    id: "months_left_analysis",
    name: "Months Left",
    category: "forecasting",
    icon: "clock",
    source: "tool",
    backend: "backend/tools/months_left_analysis.py",
    description: "Projects runway under base / optimistic / pessimistic burn scenarios.",
    inputs: ["cash on hand", "monthly burn"],
    outputs: ["months to zero", "ceiling burn for target runway"],
    agents: ["cashflow_sentinel", "financial_strategist"],
    example: "How many months of runway do we have if burn stays flat?",
  },
  {
    id: "cash_usage",
    name: "Cash Usage Breakdown",
    category: "forecasting",
    icon: "droplet",
    source: "tool",
    backend: "backend/tools/cash_usage.py",
    description: "Decomposes monthly cash burn by category — payroll, marketing, ops, infra.",
    inputs: ["payroll", "marketing", "operations", "infrastructure"],
    outputs: ["Total Burn", "Top Category %"],
    agents: ["cashflow_sentinel", "capital_allocator"],
    example: "Where is most of our cash going this month?",
  },

  /* ────── Scenarios & What-ifs ────── */
  {
    id: "discount_impact",
    name: "Discount Impact",
    category: "scenarios",
    icon: "tag",
    source: "tool",
    backend: "backend/tools/discount_impact_analysis.py",
    description: "Simulates a discount campaign — projects margin compression and viable SKU count.",
    inputs: ["discount %", "AOV", "current CM2"],
    outputs: ["viable / not-viable SKUs", "avg new CM2", "go / no-go"],
    agents: ["unit_economics", "risk_manager"],
    example: "Test a 10% Copilot price change on M365 — what survives?",
  },
  {
    id: "cv_engine",
    name: "CV Scenario Engine",
    category: "scenarios",
    icon: "target",
    source: "tool",
    backend: "backend/tools/cv_engine.py",
    description: "Customer-value engine — runs LTV uplift under retention / pricing / referral levers.",
    inputs: ["cohort base", "lever sliders"],
    outputs: ["LTV uplift", "payback delta"],
    agents: ["growth_analyst", "financial_strategist"],
    example: "What lever moves LTV the most over 6 months?",
  },

  /* ────── Operations ────── */
  {
    id: "fulfillment_signal",
    name: "Service Health Pulse",
    category: "operations",
    icon: "car",
    source: "signal",
    backend: "backend/signals/fullfillment.py",
    description: "Real-time cloud service health — request latency, queue depth, per-region congestion.",
    inputs: ["congestion %", "avg latency ms", "queue depth"],
    outputs: ["region status", "latency alert", "queue tripwire"],
    agents: ["risk_manager", "ai_finance_agent"],
    example: "Any Azure regions running hot right now?",
  },

  /* ────── Live Signals ────── */
  {
    id: "dashboard_signal",
    name: "Dashboard Signals",
    category: "signals",
    icon: "satellite",
    source: "signal",
    backend: "backend/signals/dashboard.py",
    description: "Aggregates CAC / LTV / churn / burn / runway into rolling green-amber-red signals.",
    inputs: ["LTV/CAC ratio", "churn rate %", "runway months"],
    outputs: ["overall health", "risk level"],
    agents: ["ai_finance_agent"],
    example: "Show dashboard signals.",
  },
  {
    id: "cash_flow_signal",
    name: "Cashflow Signal",
    category: "signals",
    icon: "droplet",
    source: "signal",
    backend: "backend/signals/cash_flow.py",
    description: "Watches daily cash + burn deltas; fires tripwires when burn exceeds 1.2× trailing avg.",
    inputs: ["current daily burn", "avg daily burn"],
    outputs: ["burn delta %", "tripwire alert"],
    agents: ["cashflow_sentinel"],
    example: "Did we break any cashflow tripwires this week?",
  },
  {
    id: "unit_econ_signal",
    name: "Unit Economics Signal",
    category: "signals",
    icon: "chart",
    source: "signal",
    backend: "backend/signals/unit_economics.py",
    description: "Watches CM2 / contribution stack health; flags compression vs. trailing 4-week avg.",
    inputs: ["current CM2 %", "target CM2 %"],
    outputs: ["margin gap", "compression warning"],
    agents: ["unit_economics"],
    example: "Is our contribution margin compressing?",
  },
];
