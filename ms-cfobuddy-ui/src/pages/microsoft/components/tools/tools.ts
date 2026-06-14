// @ts-nocheck
/**
 * Tools catalog — fallback used when /tools is not yet exposed by the
 * backend. Each entry mirrors one Python `@tool`-decorated function in
 * backend/tools/. The Tools view treats these the same way SkillsView
 * treats `skills.ts`: render the cards offline, override at runtime
 * when /tools comes online.
 */

export type ToolCategory =
  | "retrieval"
  | "analysis"
  | "forecasting"
  | "scenarios"
  | "operations"
  | "integration";

export type Tool = {
  id: string;
  name: string;
  category: ToolCategory;
  icon: string;
  language: "python" | "sql" | "mcp";
  backend: string;             // python path (informational)
  description: string;
  inputs: string[];
  outputs: string[];
  agents: string[];            // agents that invoke this tool
  example: string;
};

export const TOOL_CATEGORIES: Record<ToolCategory, { label: string; color: string; icon: string }> = {
  retrieval:   { label: "Retrieval & Search", color: "#0078D4", icon: "search" },
  analysis:    { label: "Financial Analysis", color: "#107C10", icon: "barChart" },
  forecasting: { label: "Forecasting",        color: "#5B5FC7", icon: "compass" },
  scenarios:   { label: "What-Ifs",           color: "#D13438", icon: "puzzle" },
  operations:  { label: "Operations",         color: "#FFB900", icon: "gear" },
  integration: { label: "Integrations",       color: "#7B48CC", icon: "lightning" },
};

const LANGUAGE_META: Record<Tool["language"], { label: string; color: string }> = {
  python: { label: "PYTHON",       color: "#00B14F" },
  sql:    { label: "SQL",          color: "#1B72E8" },
  mcp:    { label: "MCP",          color: "#A78BFA" },
};
export { LANGUAGE_META };

export const FALLBACK_TOOLS: Tool[] = [
  /* ────── Retrieval & Search ────── */
  {
    id: "search_knowledge_base",
    name: "Knowledge Base Search",
    category: "retrieval",
    icon: "search",
    language: "python",
    backend: "backend/tools/rag_search.py::search_knowledge_base",
    description:
      "Embeds the user's question, fetches top-K chunks from the pgvector store, " +
      "and returns the matched excerpts with their source filenames + cosine distance.",
    inputs: ["query", "top_k"],
    outputs: ["matched chunks", "source filenames", "cosine distance"],
    agents: ["ai_finance_agent", "risk_manager", "growth_analyst"],
    example: "Pull the Q4 2025 Azure consumption narrative on Intelligent Cloud margins.",
  },
  {
    id: "neon_list_tools",
    name: "Neon · List Tools",
    category: "integration",
    icon: "wrench",
    language: "mcp",
    backend: "backend/tools/neon_mcp.py::neon_list_tools",
    description:
      "Lists every tool the Neon MCP server exposes. Used by the planner to discover " +
      "what SQL/admin actions are available against the live Postgres branch.",
    inputs: [],
    outputs: ["tool names", "tool schemas"],
    agents: ["ai_finance_agent"],
    example: "What MCP tools can I call against Neon right now?",
  },
  {
    id: "neon_describe_schema",
    name: "Neon · Describe Schema",
    category: "integration",
    icon: "document",
    language: "mcp",
    backend: "backend/tools/neon_mcp.py::neon_describe_schema",
    description:
      "Returns table / column metadata for the active Neon branch. Lets the agent " +
      "build SQL queries that match the real schema instead of hallucinating columns.",
    inputs: ["project_id"],
    outputs: ["tables", "columns", "types"],
    agents: ["ai_finance_agent"],
    example: "Describe the public schema on Neon's main branch.",
  },
  {
    id: "neon_run_sql",
    name: "Neon · Run SQL",
    category: "integration",
    icon: "gear",
    language: "sql",
    backend: "backend/tools/neon_mcp.py::neon_run_sql",
    description:
      "Executes a read SQL query against Neon via MCP and returns the rows. The " +
      "planner picks this tool when the answer needs live numbers rather than " +
      "retrieved doc chunks.",
    inputs: ["sql", "project_id"],
    outputs: ["rows", "row count", "execution time"],
    agents: ["ai_finance_agent"],
    example: "SELECT vertical, sum(revenue) FROM deals WHERE quarter='Q4-2025' GROUP BY 1;",
  },

  /* ────── Financial Analysis ────── */
  {
    id: "calculate_growth_metrics",
    name: "Growth Metrics",
    category: "analysis",
    icon: "trendingUp",
    language: "python",
    backend: "backend/tools/metrics.py::calculate_growth_metrics",
    description:
      "Computes LTV, CAC, CAC-payback, gross margin and net LTV from AOV, COGS, " +
      "cohort size, churn and marketing spend.",
    inputs: ["aov", "cogs", "avg_orders_per_month", "monthly_churn_pct", "total_marketing_spend", "new_customers_acquired", "cohort_data"],
    outputs: ["LTV", "CAC", "Net LTV", "Payback (mo)", "Gross Margin %"],
    agents: ["growth_analyst", "ai_finance_agent"],
    example: "Calculate LTV and CAC from last month's numbers.",
  },
  {
    id: "unit_economics_quality",
    name: "Unit Economics Quality",
    category: "analysis",
    icon: "chart",
    language: "python",
    backend: "backend/tools/unit_economics_quality.py",
    description:
      "Decomposes every deal into CM1 / CM2 / CM3 contribution layers and grades " +
      "the unit-economics stack (A–F).",
    inputs: ["arpu", "discount_pct", "cogs", "cloud_cost", "platform_fee", "fixed_overhead"],
    outputs: ["CM1 / CM2 / CM3", "quality grade A–F", "narrative"],
    agents: ["unit_economics", "growth_analyst"],
    example: "Grade our unit economics for the Microsoft 365 Q4 cohort.",
  },
  {
    id: "pulse_dashboard",
    name: "Pulse Dashboard",
    category: "analysis",
    icon: "heartPulse",
    language: "python",
    backend: "backend/tools/pulse_dashboard.py",
    description:
      "One-shot health read-out: margins, runway, signals, and the most-recent " +
      "deltas — designed for the daily CFO standup.",
    inputs: [],
    outputs: ["green / amber / red signals", "narrative summary"],
    agents: ["cashflow_sentinel", "ai_finance_agent"],
    example: "Give me today's pulse.",
  },
  {
    id: "qoq_growth",
    name: "QoQ Growth %",
    category: "analysis",
    icon: "arrowUp",
    language: "python",
    backend: "backend/tools/qoq_growth.py::qoq_growth",
    description:
      "Quarter-over-quarter percent change for a series of values. Returns the " +
      "per-pair QoQ table plus the latest delta so the LLM can quote it verbatim.",
    inputs: ["numbers", "metric_name"],
    outputs: ["QoQ % per pair", "latest QoQ delta"],
    agents: ["growth_analyst", "ai_finance_agent"],
    example: "Quarter-on-quarter growth of Microsoft Cloud revenue: 1.2, 1.35, 1.48, 1.62 — what's the trend?",
  },

  /* ────── Forecasting ────── */
  {
    id: "months_left_analysis",
    name: "Months Left (Runway)",
    category: "forecasting",
    icon: "clock",
    language: "python",
    backend: "backend/tools/months_left_analysis.py",
    description:
      "Projects how many months of runway remain at the current burn rate, plus a " +
      "trim-budget sensitivity (5% / 10% / 20% cost cut).",
    inputs: ["cash_balance", "monthly_burn", "trim_pct"],
    outputs: ["runway months", "burn after trim", "scenario table"],
    agents: ["cashflow_sentinel", "risk_manager"],
    example: "How many months of runway do we have if burn stays flat?",
  },

  /* ────── What-Ifs ────── */
  {
    id: "discount_impact_analysis",
    name: "Discount Impact",
    category: "scenarios",
    icon: "tag",
    language: "python",
    backend: "backend/tools/discount_impact_analysis.py",
    description:
      "Models the P&L hit of a pricing change: ARPU erosion, take-rate, expected " +
      "incremental volume, and the breakeven contribution required to stay green.",
    inputs: ["discount_pct", "current_arpu", "price_elasticity", "duration_weeks"],
    outputs: ["margin impact", "incremental seats needed", "breakeven %"],
    agents: ["growth_analyst", "ai_finance_agent"],
    example: "Test a 10% Copilot price change on M365 Commercial.",
  },

  /* ────── Operations ────── */
  {
    id: "cash_usage",
    name: "Cash Usage Breakdown",
    category: "operations",
    icon: "wallet",
    language: "python",
    backend: "backend/tools/cash_usage.py",
    description:
      "Slices monthly cash burn by category (payroll, ops, marketing, infra) and " +
      "flags the line items that grew faster than revenue.",
    inputs: [],
    outputs: ["burn by category", "fastest-growing line items"],
    agents: ["cashflow_sentinel", "risk_manager"],
    example: "Where is our cash going this month?",
  },
  {
    id: "cv_engine",
    name: "Ops Signals (CV)",
    category: "operations",
    icon: "satellite",
    language: "python",
    backend: "backend/tools/cv_engine.py",
    description:
      "Synthesizes computer-vision-derived operational signals (packing delays, " +
      "dispatch idle time) and quantifies their cost-per-minute drag.",
    inputs: [],
    outputs: ["₹/min cost", "green/amber/red status"],
    agents: ["risk_manager", "cashflow_sentinel"],
    example: "How much are packing delays costing us this week?",
  },
];
