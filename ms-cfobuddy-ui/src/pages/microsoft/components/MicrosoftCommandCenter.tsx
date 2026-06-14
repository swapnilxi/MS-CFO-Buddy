// @ts-nocheck
"use client";
import { useState, useEffect } from "react";
import {
  LineChart, Line, BarChart, Bar, PieChart, Pie, Cell,
  XAxis, YAxis, Tooltip, ResponsiveContainer, Legend, AreaChart, Area
} from "recharts";
import { ICON_MAP } from "../../../components/icons";

/* ─── Brand Colors ─────────────────────────────────────────────────── */
/* Theme-dependent values are CSS variables (see CommandLayout.tsx GLOBAL_CSS
   for both dark + light palettes — UI_CONTEXT §2 / §2A). Theme-independent
   brand + status colors stay as direct hex so e.g. `${BRAND.primary}22` works. */
const BRAND = {
  /* Brand + status — same in both themes (UI_CONTEXT §2B, §2C) */
  primary: "#0078D4", // Microsoft Azure Blue
  food:    "#107C10", // Microsoft Xbox Green
  car:     "#FFB900", // Microsoft Yellow
  pay:     "#5B5FC7", // Microsoft Purple
  amber:   "#FFB900",
  red:     "#D13438", // Fluent Red
  green:   "#107C10", // Fluent Green
  /* Theme-dependent — swap on data-theme="light" */
  bg0:     "var(--bg0)",
  bg1:     "var(--bg1)",
  bg2:     "var(--bg2)",
  bg3:     "var(--bg3)",
  b0:      "var(--b0)",
  b1:      "var(--b1)",
  b2:      "var(--b2)",
  t0:      "var(--t0)",
  t1:      "var(--t1)",
  t2:      "var(--t2)",
  t3:      "var(--t3)",
  heading: "var(--heading)",
  fontUi:      "var(--font-ui)",
  fontDisplay: "var(--font-display)",
  fontMono:    "var(--font-mono)",
};

/* ─── Mock Data ─────────────────────────────────────────────────────── */
const QUARTERS = ["Q3 2026", "Q1 2026", "Q2 2026", "Q3 2026"];

// Sources: backend/data/Microsoft Reports/Press-Release/Microsoft-Reports-Q4-2025-Results.pdf
// and the FY2025 earnings workbook for Q1-Q3 trend history.
// Uses Q3 2026 as the current quarter, Q3 2025 for QoQ, and Q4 2024 for YoY.
const OVERALL_DATA = {
  gmv:       { values: [4932, 5354, 5774, 6077], priorYear: 5028 },
  revenue:   { values: [773, 819, 873, 906], priorYear: 764 },
  ebitda:    { values: [106, 109, 136, 148], priorYear: 97 },
  burnRate:  { values: [101, 0, 0, 0], priorYear: 0 },
  profitLossPct: { values: [10 / 773, 20 / 819, 17 / 873, 153 / 906], priorYear: 11 / 764 },
  mtus:      { values: [44.5, 46.2, 47.7, 50.5], priorYear: 43.9 },
  revenueByVertical: [
    { name: "Intelligent Cloud", value: 481, color: BRAND.food },
    { name: "Productivity",  value: 325, color: BRAND.car  },
    { name: "Personal Computing",  value: 99, color: BRAND.pay  },
  ],
  countries: [
    { country: "East US",      gmv: 52 },
    { country: "West Europe",  gmv: 44 },
    { country: "West US",      gmv: 89 },
    { country: "North Europe", gmv: 38 },
    { country: "Southeast Asia", gmv: 29 },
    { country: "East Asia",    gmv: 32 },
  ],
};

const CLOUD_DATA = {
  gmv:              { values: [3129, 3471, 3733, 3904], priorYear: 3213 },
  revenue:          { values: [415, 439, 465, 481], priorYear: 407 },
  ebitda:           { values: [63, 64, 78, 84], priorYear: 57 },
  ebitdaMargin:     { values: [0.020, 0.018, 0.0209, 0.022], priorYear: 0.0177 },
  q4Snapshot: [
    { name: "Total Revenue", value: 3904, color: BRAND.food },
    { name: "Net Revenue", value: 481, color: BRAND.t1 },
    { name: "Op Income", value: 84, color: BRAND.green },
  ],
};

const PRODUCTIVITY_DATA = {
  gmv:             { values: [1804, 1883, 2041, 2174], priorYear: 1815 },
  revenue:         { values: [282, 295, 317, 325], priorYear: 282 },
  ebitda:          { values: [159, 165, 181, 186], priorYear: 153 },
  ebitdaMargin:    { values: [0.088, 0.087, 0.0887, 0.0856], priorYear: 0.0843 },
  q4Snapshot: [
    { name: "Total Revenue", value: 2174, color: BRAND.car },
    { name: "Net Revenue", value: 325, color: BRAND.t1 },
    { name: "Op Income", value: 186, color: BRAND.green },
  ],
};

const COMPUTING_DATA = {
  revenue:       { values: [75, 84, 90, 99], priorYear: 74 },
  loanBook:      { values: [566, 708, 821, 1180], priorYear: 536 },
  ebitda:        { values: [-30, -26, -28, -25], priorYear: -27 },
  ebitdaMargin:  { values: [-0.411, -0.302, -0.3111, -0.2525], priorYear: -0.3649 },
  q4Snapshot: [
    { name: "Q4 Revenue", value: 99, color: "#1B72E8" },
    { name: "Q4 Backlog", value: 1180, color: "#7B48CC" },
    { name: "Q4 Op Loss", value: 25, color: "#00B8D4" },
  ],
};

/* ─── CEO Action Items & Recent Actions ─────────────────────────────── */
/* The first two action items are generated dynamically by the backend
   from current dashboard signals (satisfaction verdict + segment KPIs +
   CFO commentary excerpts) and cached in sample_data.json. The third
   item stays hardcoded here as a fallback / leave-it-alone row. The
   dynamic-fetch fallback is `CEO_ACTIONS_FALLBACK[0..1]` whenever the
   backend is down or returns a malformed payload.

   `cfoComment` is shown in the popup when present; otherwise we fall
   back to `aiRecommendation` plus a "Request CFO Comment" CTA. */
const CEO_ACTIONS_API = import.meta.env.VITE_API_URL ? `${import.meta.env.VITE_API_URL}/ceo-actions/generate` : "http://127.0.0.1:8000/ceo-actions/generate";

const CEO_ACTION_STATIC_TAIL = {
  id: "ceo-3",
  priority: "low",
  text: "Review Microsoft Cloud financing program expansion — $50M capex commitment",
  cfoComment: null,
  aiAnalysis: null,
  aiRecommendation: "Datacenter utilization is 78% (up from 72%) — healthy demand. The $50M capex is feasible but 38% of the spend concentrates in the East US region. Recommend a region-cap guardrail before sign-off.",
};

const CEO_ACTIONS_FALLBACK = [
  {
    id: "ceo-1",
    priority: "high",
    text: "Approve Q4 marketing reallocation — $2.4M from Productivity to Intelligent Cloud",
    cfoComment: "Intelligent Cloud segment adjusted OP INCOME margin expanded to 2.2%; reallocating now captures Q4 holiday demand. Recommend approve, with a 30-day checkpoint.",
    aiAnalysis: "Likely positive ROI if incremental Intelligent Cloud workloads hold through the quarter-end peak. Key risks: campaign cannibalization and any measurable dip in Personal Computing engagement. Track incremental workloads, segment adjusted OP INCOME margin, and Personal Computing retention weekly; set a stop-loss threshold at day 30.",
    aiRecommendation: null,
  },
  {
    id: "ceo-2",
    priority: "medium",
    text: "Sign off on East US Copilot adoption incentive program — $1.8M / 60 days",
    cfoComment: null,
    aiAnalysis: null,
    aiRecommendation: "Enterprise customer satisfaction in East US sits at 78 (target 80). The incentive likely lifts seat retention 2–3pp but compresses Productivity margin ~80bps for the period. Suggest piloting with two enterprise accounts first to validate ROI before full rollout.",
  },
  CEO_ACTION_STATIC_TAIL,
];

const RECENT_ACTIONS = [
  {
    id: "ra-1",
    text: "Approved Intelligent Cloud Azure credit campaign — East US",
    status: "completed",
    timestamp: "2h ago",
    insight: "20% Azure consumption credits, Aug 12–18 — $480K spend, projected $2.1M revenue uplift.",
    description: "Approved by CFO and CEO. Budget routed from the Intelligent Cloud campaign reserve. Campaign live across East US; live monitoring on the Intelligent Cloud dashboard.",
    aiAnalysis: "Margin impact is contained (~110bps for the period) thanks to higher ARPU on credited workloads. Recommend monitoring incremental consumption volume vs. cannibalization at day 7 — if cannibalization < 30%, the campaign is net-accretive.",
  },
  {
    id: "ra-2",
    text: "Raised M365 Commercial seat price — West Europe (22.0% → 22.5%)",
    status: "completed",
    timestamp: "yesterday",
    insight: "Seat price +50bps effective Aug 1.",
    description: "Copilot adoption incentive of $80K/mo applied to protect renewals. Change communicated to enterprise partners 14 days in advance.",
    aiAnalysis: "Net contribution +$120K/mo at current seat volumes. Churn signal: early week-1 data shows no measurable lift in cancellations. Suggest a 30-day review window before extending to other regions.",
  },
  {
    id: "ra-3",
    text: "Paused new datacenter provisioning — East US",
    status: "in-review",
    timestamp: "3d ago",
    insight: "Provisioning paused pending capacity review.",
    description: "Capacity utilization ticked above tolerance (>92%) for two consecutive weeks. Capacity team deployed tightened workload-placement rules.",
    aiAnalysis: "Utilization has since fallen to 84%. The capacity team's tightened placement rules appear effective. Consider phased re-opening at 20% of original provisioning volume to validate the rules in production.",
  },
  {
    id: "ra-4",
    text: "Renewed strategic ISV partnership — SAP",
    status: "completed",
    timestamp: "5d ago",
    insight: "3-year renewal, margin 12% → 14%. +$1.6M annual revenue impact.",
    description: "Renewal signed Aug 5. Margin uplift applied to all new agreements effective Aug 10.",
    aiAnalysis: "Strong execution — the 200bps margin gain places Microsoft in the top quartile vs. peer cloud platforms. Consider extending the same value-based model to upcoming ISV partnership renewals.",
  },
];

const PRIORITY_COLOR = { high: "#FF3D5A", medium: "#FFB020", low: "#00B14F" };
const STATUS_STYLE = {
  completed:  { dot: "#00B14F", label: "DONE" },
  "in-review":{ dot: "#FFB020", label: "REVIEW" },
  pending:    { dot: "#1B72E8", label: "PENDING" },
};

/* ─── Helpers ───────────────────────────────────────────────────────── */
function valuesOf(series) { return Array.isArray(series) ? series : series?.values || []; }
function last(series) { const vals = valuesOf(series); return vals[vals.length - 1]; }
function prev(series) { const vals = valuesOf(series); return vals[vals.length - 2]; }
function growth(current, base) {
  if (current == null || base == null || base === 0) return null;
  return (current - base) / Math.abs(base);
}
function qoq(series) { return growth(last(series), prev(series)); }
function yoy(series) { return growth(last(series), series?.priorYear); }
function toChart(series) {
  const vals = valuesOf(series);
  return QUARTERS.map((m, i) => ({ m, v: vals[i] }));
}

function fmt(v, type) {
  if (v == null) return "—";
  switch (type) {
    case "usdm": return `$${v.toFixed(1)}M`;
    case "usd":  return `$${v.toFixed(1)}`;
    case "pct":  return `${(Math.abs(v) <= 1 ? v * 100 : v).toFixed(1)}%`;
    case "k":    return `${v}K`;
    case "m":    return `${v.toFixed(1)}M`;
    case "mo":   return `${v.toFixed(1)} mo`;
    default:     return String(v);
  }
}

function DeltaBadge({ arr, type, lowerIsBetter = false, inline = false }) {
  const metrics = [
    { label: "QoQ", value: qoq(arr) },
    { label: "YoY", value: yoy(arr) },
  ].filter(m => m.value != null);

  if (!metrics.length) return null;

  return (
    <span style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
      {metrics.map(({ label, value }) => {
        const up = value >= 0;
        const good = lowerIsBetter ? !up : up;
        const color = good ? BRAND.green : BRAND.red;
        const sign = up ? "+" : "";
        return (
          <span key={label} style={{ fontFamily: BRAND.fontMono, fontSize: 9, color, letterSpacing: ".04em" }}>
            {up ? "▲" : "▼"} {sign}{(value * 100).toFixed(1)}% {label}
          </span>
        );
      })}
    </span>
  );
}

const TOOLTIP_STYLE = {
  backgroundColor: BRAND.bg2,
  border: `1px solid ${BRAND.b1}`,
  borderRadius: 6,
  fontFamily: BRAND.fontMono,
  fontSize: 10,
  color: BRAND.t0,
};

function CT({ active, payload, label }) {
  if (!active || !payload?.length) return null;
  return (
    <div style={TOOLTIP_STYLE}>
      <div style={{ color: BRAND.t1, marginBottom: 4 }}>{label}</div>
      {payload.map((p, i) => (
        <div key={i} style={{ color: p.color || BRAND.t0 }}>{p.name}: {p.value}</div>
      ))}
    </div>
  );
}

const TICK = { fontFamily: BRAND.fontMono, fontSize: 9, fill: BRAND.t2 };

/* ─── Shared Components ─────────────────────────────────────────────── */
const TERM_DEFINITIONS = [
  { key: "ltv:cac", short: "LTV:CAC", description: "Ratio of customer lifetime value to acquisition cost. Higher means each acquired customer creates more value than it costs to acquire them." },
  { key: "gmv", short: "Revenue", description: "Total revenue: total value of products, subscriptions, and cloud consumption before discounts, refunds, partner payouts, and other costs." },
  { key: "ebitda margin", short: "Op Margin", description: "Adjusted OP INCOME divided by revenue, depending on the segment. It shows operating profitability as a percentage of the activity base." },
  { key: "ebitda", short: "OP INCOME", description: "Earnings before interest, taxes, depreciation, and amortization. It approximates operating profit before financing, tax, and non-cash accounting charges." },
  { key: "tpv", short: "Devices Sold", description: "Total device volume: total units of Surface, Xbox, and other hardware sold through More Personal Computing." },
  { key: "arpu", short: "ARPU", description: "Average Revenue Per User: average revenue generated by one active user over a period." },
  { key: "aov", short: "ACV", description: "Average Contract Value: average customer spend per deal before unit costs are applied." },
  { key: "cac", short: "CAC", description: "Customer Acquisition Cost: average sales and marketing cost needed to acquire one new customer." },
  { key: "ltv", short: "LTV", description: "Lifetime Value: estimated gross profit a customer contributes over their active relationship with the business." },
  { key: "cm", short: "CM", description: "Contribution Margin: revenue left after variable costs like incentives, cloud costs, payment fees, and support." },
  { key: "contribution margin", short: "Contribution Margin", description: "Revenue left after variable costs like incentives, cloud costs, payment fees, and support." },
  { key: "take rate", short: "Take Rate", description: "Share of each deal that Microsoft keeps as platform revenue before operating costs." },
  { key: "burn rate", short: "Burn Rate", description: "Quarterly cash consumed when adjusted free cash flow is negative. Q3 2026 adjusted FCF was positive, so burn is zero." },
  { key: "burn", short: "Burn", description: "Cash spent faster than cash is generated during the period. Lower burn extends runway." },
  { key: "profit / loss", short: "Profit / Loss %", description: "Profit or loss for the quarter divided by group revenue. For Q3 2026 this is $153M profit divided by $906M revenue." },
  { key: "runway", short: "Runway", description: "Estimated months before cash runs out at the current or forecast burn rate." },
  { key: "default rate", short: "Churn Rate", description: "Share of subscriptions or seats expected to lapse and not renew. Lower is healthier." },
  { key: "finance revenue", short: "Computing Revenue", description: "Revenue from More Personal Computing products such as Windows, devices, gaming, and search." },
  { key: "financial services revenue", short: "Personal Computing Revenue", description: "Revenue from More Personal Computing products such as Windows, devices, gaming, and search." },
  { key: "loan book", short: "Backlog", description: "Total contracted commercial bookings not yet recognized as revenue." },
  { key: "net cash liquidity", short: "Net Cash Liquidity", description: "Cash liquidity after borrowings and related debt. It shows balance-sheet capacity available for investment or risk absorption." },
  { key: "free cash flow", short: "Free Cash Flow", description: "Cash generated after operating needs and capital spending adjustments. Positive FCF indicates the business is producing cash." },
  { key: "incentive spend", short: "Incentive Spend", description: "Cash spent on partner, developer, or customer incentives to support adoption, demand, or retention." },
  { key: "rider cost", short: "Cloud Cost", description: "Average cloud serving cost allocated to each workload." },
  { key: "avg fare", short: "Avg Deal Size", description: "Average customer contract value per closed deal." },
  { key: "monthly burn", short: "Monthly Burn", description: "Net cash used in a month after operating inflows and outflows." },
  { key: "cash runway", short: "Cash Runway", description: "Estimated months before cash runs out at the current or forecast burn rate." },
  { key: "net revenue", short: "Net Revenue", description: "Revenue retained after discounts, refunds, taxes, partner payouts, and similar deductions." },
];

function getTermDefinition(label) {
  const raw = String(label || "").toLowerCase();
  return TERM_DEFINITIONS.find(t => raw.includes(t.key));
}

function TermLabel({ label, style = {}, iconColor = BRAND.t3 }) {
  const [open, setOpen] = useState(false);
  const term = getTermDefinition(label);
  const display = style.marginBottom != null ? "flex" : "inline-flex";

  if (!term) return <span style={style}>{label}</span>;

  return (
    <span style={{ ...style, display, alignItems: "center", gap: 5, position: "relative", maxWidth: "100%" }}>
      <span>{label}</span>
      <button
        type="button"
        aria-label={`What is ${term.short}?`}
        title={term.description}
        onMouseEnter={() => setOpen(true)}
        onMouseLeave={() => setOpen(false)}
        onFocus={() => setOpen(true)}
        onBlur={() => setOpen(false)}
        onClick={(e) => {
          e.stopPropagation();
          setOpen(v => !v);
        }}
        style={{
          width: 14, height: 14, borderRadius: "50%",
          border: `1px solid ${iconColor}88`,
          background: "transparent",
          color: iconColor,
          cursor: "pointer",
          display: "inline-flex", alignItems: "center", justifyContent: "center",
          fontFamily: BRAND.fontMono, fontSize: 9, lineHeight: 1,
          padding: 0, flexShrink: 0,
        }}
      >
        i
      </button>
      {open && (
        <span
          role="tooltip"
          style={{
            position: "absolute", left: 0, top: "calc(100% + 7px)", zIndex: 20,
            width: 240, maxWidth: "min(240px, 70vw)",
            background: BRAND.bg1, border: `1px solid ${BRAND.b1}`,
            borderRadius: 8, boxShadow: "0 12px 28px rgba(0,0,0,.32)",
            padding: "9px 10px",
            fontFamily: BRAND.fontUi, fontSize: 11, fontWeight: 500,
            lineHeight: 1.45, letterSpacing: 0, textTransform: "none",
            color: BRAND.t0, whiteSpace: "normal",
          }}
        >
          {term.description}
        </span>
      )}
    </span>
  );
}

function KpiCard({ label, value, arr, type, lowerIsBetter = false, accent, calculation }) {
  return (
    <div style={{
      background: BRAND.bg2, border: `1px solid ${BRAND.b0}`,
      borderTop: `2px solid ${accent}`, borderRadius: 10,
      padding: "12px 14px", display: "flex", flexDirection: "column", gap: 5
    }}>
      <TermLabel label={label} iconColor={accent || BRAND.t3} style={{ fontFamily: BRAND.fontMono, fontSize: 9, color: BRAND.t2, letterSpacing: ".1em", textTransform: "uppercase" }} />
      <div style={{ fontFamily: BRAND.fontMono, fontSize: 22, fontWeight: 700, color: BRAND.heading, lineHeight: 1.1 }}>{value}</div>
      {calculation && (
        <div style={{
          fontFamily: BRAND.fontMono, fontSize: 9, color: BRAND.t2,
          lineHeight: 1.35, letterSpacing: ".02em",
        }}>
          {calculation}
        </div>
      )}
      {arr && <DeltaBadge arr={arr} type={type} lowerIsBetter={lowerIsBetter} />}
    </div>
  );
}

/* ─── Customer Satisfaction Card ───────────────────────────────────────
 * Replaces the old "Burn Rate" KPI tile. The card fetches a satisfaction
 * verdict from POST /satisfaction/analyze on mount and on every refresh
 * click; the backend runs a RAG retrieval over the Microsoft KB (CFO commentary
 * + event reports) and asks the LLM to score the current posture as
 * poor / satisfactory / good.
 *
 * Visible chrome matches KpiCard so the dashboard grid stays uniform.
 * The refresh and info icon buttons sit in the top-right corner.
 */

const SATISFACTION_API = import.meta.env.VITE_API_URL ? `${import.meta.env.VITE_API_URL}/satisfaction/analyze` : "http://127.0.0.1:8000/satisfaction/analyze";

// Renamed from STATUS_STYLE to avoid colliding with the existing module-
// level STATUS_STYLE constant used by the CEO Actions modal upstream.
const SAT_STATUS_STYLE = {
  good:         { label: "GOOD",         color: BRAND.green },
  satisfactory: { label: "SATISFACTORY", color: BRAND.amber },
  poor:         { label: "POOR",         color: BRAND.red   },
};

function CustomerSatisfactionCard() {
  const [data,    setData]    = useState(null);
  const [loading, setLoading] = useState(false);
  const [error,   setError]   = useState(null);
  const [infoOpen, setInfoOpen] = useState(false);
  const [detailOpen, setDetailOpen] = useState(false);

  const fetchStatus = async () => {
    setLoading(true);
    setError(null);
    try {
      const r = await fetch(SATISFACTION_API, { method: "POST" });
      if (!r.ok) throw new Error(`HTTP ${r.status}`);
      setData(await r.json());
    } catch (e) {
      setError(e?.message || "fetch failed");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => { fetchStatus(); }, []);

  const status = (data?.status || "satisfactory").toLowerCase();
  const meta   = SAT_STATUS_STYLE[status] || SAT_STATUS_STYLE.satisfactory;
  const accent = meta.color;

  // Buttons inside the header stop click propagation so they don't open
  // the detail modal — only clicks on the card body proper do.
  const stop = (handler) => (e) => { e.stopPropagation(); handler && handler(); };
  const cardClickable = !!data;  // don't open the modal until we have data

  return (
    <div
      onClick={cardClickable ? () => setDetailOpen(true) : undefined}
      style={{
      position: "relative", height: "100%",
      background: BRAND.bg2, border: `1px solid ${BRAND.b0}`,
      borderTop: `2px solid ${accent}`, borderRadius: 10,
      padding: "14px 16px", display: "flex", flexDirection: "column", gap: 10,
      cursor: cardClickable ? "pointer" : "default",
      transition: "border-color .15s, background .15s",
    }}
      onMouseEnter={e => { if (cardClickable) e.currentTarget.style.borderColor = `${accent}88`; }}
      onMouseLeave={e => { e.currentTarget.style.borderColor = BRAND.b0; }}
      title={cardClickable ? "Click for full details, sources, and agent reasoning" : undefined}
    >
      {/* Header row: label + action buttons */}
      <div style={{
        display: "flex", alignItems: "center", justifyContent: "space-between", gap: 8,
      }}>
        <TermLabel
          label="Customer Satisfaction"
          iconColor={accent}
          style={sectionHeadingStyle({ size: "lg", color: BRAND.heading })}
        />
        <div style={{ display: "flex", gap: 4 }}>
          <button
            onClick={stop(fetchStatus)}
            disabled={loading}
            title={loading ? "Analysing…" : "Refresh — re-run the AI analysis"}
            style={iconBtnStyle(loading)}
          >
            <span style={{
              display: "inline-block",
              transition: "transform .25s",
              animation: loading ? "satref-spin .9s linear infinite" : "none",
            }}>↻</span>
          </button>
          <button
            onClick={stop(() => setInfoOpen(o => !o))}
            title="What does this card do?"
            aria-expanded={infoOpen}
            style={iconBtnStyle(false, infoOpen ? accent : undefined)}
          >
            i
          </button>
        </div>
      </div>

      {/* Big status + score */}
      <div style={{ display: "flex", alignItems: "baseline", gap: 12, flexWrap: "wrap" }}>
        <span style={{
          padding: "3px 10px", borderRadius: 999,
          background: `${accent}1f`, color: accent,
          border: `1px solid ${accent}55`,
          fontFamily: BRAND.fontMono, fontSize: 10, letterSpacing: ".12em",
          fontWeight: 700,
        }}>{meta.label}</span>
        <span style={{
          fontFamily: BRAND.fontMono, fontSize: 22, fontWeight: 700,
          color: BRAND.heading, lineHeight: 1.1,
        }}>
          {loading && !data ? "—" : (data?.score ?? "—")}
          <span style={{
            marginLeft: 4, fontSize: 11, fontWeight: 500, color: BRAND.t3,
          }}>/100</span>
        </span>
      </div>

      {/* Headline */}
      {data?.headline && (
        <div style={{
          fontSize: 12, color: BRAND.t1, lineHeight: 1.4,
          wordBreak: "break-word",
        }}>{data.headline}</div>
      )}

      {/* Driver bullets */}
      {data?.drivers?.length > 0 && (
        <ul style={{
          margin: 0, padding: "0 0 0 14px",
          display: "flex", flexDirection: "column", gap: 2,
          fontFamily: BRAND.fontMono, fontSize: 10, color: BRAND.t2,
          lineHeight: 1.45,
        }}>
          {data.drivers.slice(0, 3).map((d, i) => (
            <li key={i} style={{ wordBreak: "break-word" }}>{d}</li>
          ))}
        </ul>
      )}

      {error && (
        <div style={{
          fontFamily: BRAND.fontMono, fontSize: 10, color: BRAND.red,
          letterSpacing: ".02em",
        }}>Error: {error}</div>
      )}

      {/* Footer: timestamp + analysing indicator */}
      <div style={{
        display: "flex", alignItems: "center", justifyContent: "space-between",
        gap: 8, marginTop: "auto", paddingTop: 2,
        fontFamily: BRAND.fontMono, fontSize: 9, color: BRAND.t3,
        letterSpacing: ".06em",
      }}>
        <span>
          {loading
            ? "AI agent analysing…"
            : data?.as_of
              ? `Updated ${formatTime(data.as_of)}`
              : "Awaiting first analysis"}
        </span>
        {data?.sources?.length > 0 && (
          <span title="Sources retrieved by the RAG pipeline for this analysis">
            {data.sources.length} source{data.sources.length === 1 ? "" : "s"}
          </span>
        )}
      </div>

      {/* Info popover */}
      {infoOpen && (
        <div
          role="dialog"
          onClick={(e) => { e.stopPropagation(); setInfoOpen(false); }}
          style={{
            position: "absolute", top: 38, right: 10, zIndex: 5,
            width: 260, padding: "10px 12px",
            background: BRAND.bg1, border: `1px solid ${BRAND.b1}`,
            borderTop: `2px solid ${accent}`,
            borderRadius: 8,
            boxShadow: "0 10px 30px rgba(0,0,0,.35)",
            fontSize: 11.5, lineHeight: 1.55, color: BRAND.t1,
            cursor: "pointer",
          }}
        >
          <div style={{
            fontFamily: BRAND.fontMono, fontSize: 9, color: accent,
            letterSpacing: ".12em", textTransform: "uppercase", marginBottom: 6,
          }}>How this works</div>
          AI agent analyses based on recent event reports and CFO comments
          retrieved from the Microsoft knowledge base, then scores the current
          customer and partner satisfaction posture from <b>poor</b> →
          <b> satisfactory</b> → <b>good</b>. Click ↻ to re-run, or click
          the card body to see sources + the agent's reasoning.
        </div>
      )}

      {/* Local keyframes for the refresh spinner. Scoped inline so we
          don't have to touch the global stylesheet for one card. */}
      <style>{`@keyframes satref-spin {
        from { transform: rotate(0deg); }
        to   { transform: rotate(360deg); }
      }`}</style>

      {/* Detail modal — opens when the user clicks anywhere on the card
          body. Reuses the shared Modal shell defined upstream so it has
          the same backdrop, focus-trap, and ✕ close behavior as the
          CEO Actions / Recent Activity modals on this dashboard. */}
      <Modal
        open={detailOpen}
        onClose={() => setDetailOpen(false)}
        accent={accent}
        eyebrow={`Customer Satisfaction · ${meta.label}`}
        title={data?.headline || "Analysis result"}
      >
        {data && (
          <SatisfactionDetailBody data={data} accent={accent}/>
        )}
      </Modal>
    </div>
  );
}

function SatisfactionDetailBody({ data, accent }) {
  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 14 }}>
      {/* Score + status row */}
      <div style={{ display: "flex", alignItems: "center", gap: 14 }}>
        <div style={{
          padding: "6px 14px", borderRadius: 999,
          background: `${accent}1f`, color: accent,
          border: `1px solid ${accent}55`,
          fontFamily: BRAND.fontMono, fontSize: 11, letterSpacing: ".14em",
          fontWeight: 700,
        }}>{(data.status || "").toUpperCase()}</div>
        <div style={{
          fontFamily: BRAND.fontMono, fontSize: 28, fontWeight: 700,
          color: BRAND.heading, lineHeight: 1,
        }}>
          {data.score ?? "—"}
          <span style={{ marginLeft: 4, fontSize: 12, fontWeight: 500, color: BRAND.t3 }}>/100</span>
        </div>
        <div style={{ flex: 1 }}/>
        {data.as_of && (
          <div style={{
            fontFamily: BRAND.fontMono, fontSize: 9, color: BRAND.t3,
            letterSpacing: ".08em", textTransform: "uppercase",
          }}>Updated {data.as_of}</div>
        )}
      </div>

      {/* Drivers — full list, not truncated to 3 */}
      {data.drivers?.length > 0 && (
        <section>
          <div style={sectionHeadingStyle({ size: "md", marginBottom: 8 })}>Key drivers</div>
          <ul style={{
            margin: 0, padding: "0 0 0 18px",
            display: "flex", flexDirection: "column", gap: 4,
            fontSize: 12.5, color: BRAND.t1, lineHeight: 1.55,
          }}>
            {data.drivers.map((d, i) => (
              <li key={i} style={{ wordBreak: "break-word" }}>{d}</li>
            ))}
          </ul>
        </section>
      )}

      {/* Agent reasoning */}
      {data.reasoning && (
        <section style={{
          padding: "10px 12px",
          background: `${accent}0d`,
          border: `1px solid ${accent}33`,
          borderLeft: `3px solid ${accent}`,
          borderRadius: 6,
        }}>
          <div style={sectionHeadingStyle({ size: "md", accent, marginBottom: 8 })}>Agent thinking</div>
          <div style={{
            fontSize: 12.5, color: BRAND.t1, lineHeight: 1.65,
            fontStyle: "italic",
          }}>{data.reasoning}</div>
        </section>
      )}

      {/* Recommended action items — each row shows the action title with
          a two-part rationale below it: WHY (what happened / root cause)
          + ACTION (what to take). Grounded in the retrieved CFO action
          items by the prompt; falls back gracefully if any field is missing. */}
      {data.recommendations?.length > 0 && (
        <section>
          <div style={sectionHeadingStyle({ size: "md", marginBottom: 8 })}>
            Recommended actions · {data.recommendations.length}
          </div>
          <div style={{ display: "flex", flexDirection: "column", gap: 8 }}>
            {data.recommendations.map((r, i) => (
              <div key={i} style={{
                background: BRAND.bg2, border: `1px solid ${BRAND.b0}`,
                borderLeft: `3px solid ${accent}`, borderRadius: 6,
                padding: "10px 12px",
                display: "flex", flexDirection: "column", gap: 6,
              }}>
                <div style={{
                  display: "flex", alignItems: "baseline", gap: 8,
                }}>
                  <span style={{
                    fontFamily: BRAND.fontMono, fontSize: 10, color: accent,
                    fontWeight: 700, letterSpacing: ".06em",
                  }}>#{i + 1}</span>
                  <span style={{
                    fontSize: 13, fontWeight: 600, color: BRAND.heading,
                    lineHeight: 1.35, wordBreak: "break-word",
                  }}>{r.title || `Action ${i + 1}`}</span>
                </div>

                {r.why && (
                  <div>
                    <div style={sectionHeadingStyle({ size: "sm", accent: BRAND.amber, marginBottom: 4 })}>Why this happened</div>
                    <div style={{
                      fontSize: 12.5, color: BRAND.t1, lineHeight: 1.55,
                      wordBreak: "break-word",
                    }}>{r.why}</div>
                  </div>
                )}

                {r.action && (
                  <div>
                    <div style={sectionHeadingStyle({ size: "sm", accent: BRAND.green, marginBottom: 4 })}>Action to take</div>
                    <div style={{
                      fontSize: 12.5, color: BRAND.t1, lineHeight: 1.55,
                      wordBreak: "break-word",
                    }}>{r.action}</div>
                  </div>
                )}
              </div>
            ))}
          </div>
        </section>
      )}

      {/* Sources used */}
      {data.sources?.length > 0 && (
        <section>
          <div style={sectionHeadingStyle({ size: "md", marginBottom: 8 })}>
            Sources retrieved · {data.sources.length}
          </div>
          <div style={{ display: "flex", flexDirection: "column", gap: 8 }}>
            {dedupeSatSources(data.sources).map((s, i) => (
              <div key={`${s.source}-${i}`} style={{
                background: BRAND.bg2, border: `1px solid ${BRAND.b0}`,
                borderLeft: `2px solid ${accent}`, borderRadius: 4,
                padding: "6px 10px",
                display: "flex", alignItems: "center", gap: 8,
              }}>
                <span style={{
                  fontFamily: BRAND.fontMono, fontSize: 10, color: BRAND.t3,
                  minWidth: 16, textAlign: "right",
                }}>[{i + 1}]</span>
                <div style={{
                  fontFamily: BRAND.fontMono, fontSize: 11, fontWeight: 600,
                  color: BRAND.t0, wordBreak: "break-all", letterSpacing: ".02em",
                  flex: 1,
                }}>{s.source}</div>
              </div>
            ))}
          </div>
        </section>
      )}

      {data.trace_id && (
        <div style={{
          fontFamily: BRAND.fontMono, fontSize: 9, color: BRAND.t3,
          letterSpacing: ".08em", textTransform: "uppercase",
        }}>Trace · {data.trace_id} · open the Logs tab for the full event timeline</div>
      )}
    </div>
  );
}

function dedupeSatSources(sources) {
  const byFile = new Map();
  for (const s of sources || []) {
    if (!s || !s.source) continue;
    const prev = byFile.get(s.source);
    if (!prev || (s.distance ?? Infinity) < (prev.distance ?? Infinity)) {
      byFile.set(s.source, s);
    }
  }
  return Array.from(byFile.values()).sort(
    (a, b) => (a.distance ?? Infinity) - (b.distance ?? Infinity)
  );
}

/* ─── AI Explanation card (per business function) ───────────────────────
 * Slotted into the Intelligent Cloud / Productivity / Personal Computing tabs.
 *
 * Lifecycle:
 *   - On mount, GET /business-function/{name}/explain
 *       * Backend returns the cached explanation from sample_data.json
 *         if one exists; otherwise it generates a fresh one with the
 *         LLM and persists it back to sample_data.json before returning.
 *   - Top-right "↻" re-fetches with ?refresh=1 (force regenerate).
 *   - "Analyse more with AI →" button does NOT call the backend; it
 *     hands a context-rich prompt to the right-hand chat panel via
 *     `onSendToChat`, where the regular agent stack picks it up.
 */

const EXPLAIN_API = (name) =>
  `${import.meta.env.VITE_API_URL || "http://127.0.0.1:8000"}/business-function/${name}/explain`;

function AIExplanationCard({ name, displayName, accent, kpis = [], onSendToChat }) {
  const [data,    setData]    = useState(null);
  const [loading, setLoading] = useState(false);
  const [error,   setError]   = useState(null);

  const load = async (refresh = false) => {
    setLoading(true);
    setError(null);
    try {
      const url = EXPLAIN_API(name) + (refresh ? "?refresh=1" : "");
      const r = await fetch(url);
      if (!r.ok) throw new Error(`HTTP ${r.status}`);
      setData(await r.json());
    } catch (e) {
      setError(e?.message || "fetch failed");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => { load(false); }, [name]);

  // Build the prompt we hand to the chat panel. We include the segment's
  // KPI snapshot (passed in from the parent tab so the chat agent has
  // the same numbers in context) plus the explanation, drivers, and any
  // action items the cached analysis surfaced. This way the agent stack
  // continues the conversation with the SAME context the user is seeing.
  const handleSendToChat = () => {
    if (!onSendToChat) return;
    const kpiLines = (kpis || [])
      .map((k) => `- ${k.label}: ${k.value}`)
      .join("\n");
    const expl = data?.explanation
      ? `\n\nAI explanation so far:\n${data.explanation}`
      : "";
    const driverLines = (data?.drivers || []).length > 0
      ? `\n\nKey drivers:\n${data.drivers.map((d) => `- ${d}`).join("\n")}`
      : "";
    const actionLines = (data?.action_items || []).length > 0
      ? "\n\nProposed action items so far:\n" + data.action_items
          .map((r, i) =>
            `${i + 1}. ${r.title || "Action"}` +
            (r.why    ? `\n   Why: ${r.why}`       : "") +
            (r.action ? `\n   Action: ${r.action}` : "")
          )
          .join("\n")
      : "";
    const text =
      `Analyse the ${displayName} business function (Q3 2026) in more depth.\n\n` +
      `Headline KPIs:\n${kpiLines}${expl}${driverLines}${actionLines}\n\n` +
      `Focus on QoQ momentum, the biggest swing factor, and any risks for next quarter.`;
    onSendToChat(text);
  };

  return (
    <div style={{
      background: BRAND.bg2, border: `1px solid ${BRAND.b0}`,
      borderTop: `2px solid ${accent}`, borderRadius: 10,
      padding: "14px 16px", display: "flex", flexDirection: "column", gap: 10,
    }}>
      {/* Header */}
      <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", gap: 8 }}>
        <div>
          <TermLabel
            label="AI Explanation"
            iconColor={accent}
            style={sectionHeadingStyle({ size: "lg", color: BRAND.heading })}
          />
          {data?.cached && !loading && (
            <span style={{ ...metaBadgeStyle(), marginLeft: 10 }}>cached</span>
          )}
        </div>
        <button
          onClick={() => load(true)}
          disabled={loading}
          title={loading ? "Generating…" : "Re-run the analysis (overwrites the cached result)"}
          style={iconBtnStyle(loading)}
        >
          <span style={{
            display: "inline-block",
            animation: loading ? "satref-spin .9s linear infinite" : "none",
          }}>↻</span>
        </button>
      </div>

      {/* Loading / empty */}
      {loading && !data && (
        <div style={{
          fontFamily: BRAND.fontMono, fontSize: 11, color: BRAND.t2,
          letterSpacing: ".04em",
        }}>AI agent analysing…</div>
      )}
      {error && (
        <div style={{
          fontFamily: BRAND.fontMono, fontSize: 11, color: BRAND.red,
        }}>Error: {error}</div>
      )}

      {/* Explanation body */}
      {data?.explanation && (
        <div style={{
          fontSize: 13, lineHeight: 1.65, color: BRAND.t0,
          wordBreak: "break-word",
        }}>{data.explanation}</div>
      )}

      {/* Drivers */}
      {data?.drivers?.length > 0 && (
        <div>
          <div style={sectionHeadingStyle({ size: "md", marginBottom: 6 })}>Key drivers</div>
          <ul style={{
            margin: 0, padding: "0 0 0 16px",
            display: "flex", flexDirection: "column", gap: 3,
            fontSize: 12, color: BRAND.t1, lineHeight: 1.55,
          }}>
            {data.drivers.map((d, i) => <li key={i}>{d}</li>)}
          </ul>
        </div>
      )}

      {/* Outlook */}
      {data?.outlook && (
        <div style={{
          padding: "8px 10px",
          background: `${accent}0d`,
          border: `1px solid ${accent}33`,
          borderLeft: `2px solid ${accent}`,
          borderRadius: 4,
          fontSize: 12, lineHeight: 1.55, color: BRAND.t1, fontStyle: "italic",
        }}>
          <span style={{
            ...sectionHeadingStyle({ size: "md", accent }),
            marginRight: 8, fontStyle: "normal",
          }}>Outlook</span>
          {data.outlook}
        </div>
      )}

      {/* Action items — 2-3 LLM-generated recommendations specific to this
          segment. Same {title, why, action} schema as the satisfaction
          recommendations card. Cached in sample_data.json on first
          generation; ↻ regenerates. */}
      {data?.action_items?.length > 0 && (
        <div>
          <div style={sectionHeadingStyle({ size: "md", marginBottom: 8 })}>
            Action items · {data.action_items.length}
          </div>
          <div style={{ display: "flex", flexDirection: "column", gap: 6 }}>
            {data.action_items.map((r, i) => (
              <div key={i} style={{
                background: BRAND.bg1, border: `1px solid ${BRAND.b0}`,
                borderLeft: `2px solid ${accent}`, borderRadius: 6,
                padding: "8px 10px",
                display: "flex", flexDirection: "column", gap: 5,
              }}>
                <div style={{ display: "flex", alignItems: "baseline", gap: 8 }}>
                  <span style={{
                    fontFamily: BRAND.fontMono, fontSize: 9, color: accent,
                    fontWeight: 700, letterSpacing: ".06em",
                  }}>#{i + 1}</span>
                  <span style={{
                    fontSize: 12.5, fontWeight: 600, color: BRAND.heading,
                    lineHeight: 1.35, wordBreak: "break-word",
                  }}>{r.title || `Action ${i + 1}`}</span>
                </div>
                {r.why && (
                  <div>
                    <div style={{
                      fontFamily: BRAND.fontMono, fontSize: 8, color: BRAND.amber,
                      letterSpacing: ".12em", textTransform: "uppercase", marginBottom: 2,
                    }}>Why</div>
                    <div style={{
                      fontSize: 11.5, color: BRAND.t1, lineHeight: 1.5,
                      wordBreak: "break-word",
                    }}>{r.why}</div>
                  </div>
                )}
                {r.action && (
                  <div>
                    <div style={{
                      fontFamily: BRAND.fontMono, fontSize: 8, color: BRAND.green,
                      letterSpacing: ".12em", textTransform: "uppercase", marginBottom: 2,
                    }}>Action</div>
                    <div style={{
                      fontSize: 11.5, color: BRAND.t1, lineHeight: 1.5,
                      wordBreak: "break-word",
                    }}>{r.action}</div>
                  </div>
                )}
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Action button + meta */}
      <div style={{
        display: "flex", alignItems: "center", justifyContent: "space-between",
        gap: 8, marginTop: 2,
      }}>
        <button
          onClick={handleSendToChat}
          disabled={!data && !error}
          title="Send this segment's context to the agent chat for deeper analysis"
          style={{
            padding: "7px 14px", borderRadius: 6,
            background: `${accent}1a`, color: accent,
            border: `1px solid ${accent}55`,
            fontFamily: BRAND.fontMono, fontSize: 10,
            letterSpacing: ".08em", textTransform: "uppercase",
            cursor: (!data && !error) ? "default" : "pointer",
            opacity: (!data && !error) ? 0.5 : 1,
          }}
        >
          Analyse more with AI →
        </button>
        {data?.generated_at && (
          <span style={{
            fontFamily: BRAND.fontMono, fontSize: 9, color: BRAND.t3,
            letterSpacing: ".06em",
          }}>{data.generated_at}</span>
        )}
      </div>
    </div>
  );
}


function iconBtnStyle(disabled, accentOverride) {
  return {
    width: 28, height: 28, borderRadius: 7,
    background: accentOverride ? `${accentOverride}14` : "transparent",
    border: `1px solid ${accentOverride || BRAND.b0}`,
    color: accentOverride || BRAND.t1,
    cursor: disabled ? "default" : "pointer",
    opacity: disabled ? 0.5 : 1,
    fontFamily: BRAND.fontMono, fontSize: 13, lineHeight: 1,
    display: "inline-flex", alignItems: "center", justifyContent: "center",
    padding: 0, fontStyle: "normal",
  };
}

/* Section heading scale, Microsoft-website-inspired.
 *
 *   sm: 10 px — micro-labels inside an inner card (e.g. "Why this happened",
 *               "Action to take"). Already prominent enough that the eye
 *               registers it without dominating the surrounding text.
 *   md: 12 px — sub-section heading inside a modal or card (e.g. "Key drivers",
 *               "Recommended actions", "Sources retrieved", "Action items").
 *   lg: 13 px — top-level card title on the dashboard ("CEO Action Items · Today",
 *               "Recent Actions", "Vertical Breakdown", ChartCard headers).
 *
 * Always uppercase + monospaced (it's a command-center aesthetic), but with
 * heavier weight and a tighter letter-space than the prior 9 px style so the
 * eye treats them as proper headings instead of decoration.
 */
const SECTION_HEADING_SIZE = { sm: 10, md: 12, lg: 13 };
function sectionHeadingStyle(opts = {}) {
  const { size = "md", color = BRAND.t1, marginBottom = 0, accent = false } = opts;
  return {
    fontFamily: BRAND.fontMono,
    fontSize: SECTION_HEADING_SIZE[size] ?? SECTION_HEADING_SIZE.md,
    color: accent || color,
    fontWeight: 700,
    letterSpacing: size === "lg" ? ".05em" : ".06em",
    textTransform: "uppercase",
    marginBottom,
    lineHeight: 1.2,
  };
}

/* Right-aligned meta badge that sits next to a section heading
 * ("3 OPEN", "LAST 7 DAYS", "5 SOURCES"). Slightly de-emphasized
 * vs. the heading but still readable — bumped from the prior 9 px so
 * it doesn't look anemic next to the new heading scale. */
function metaBadgeStyle(opts = {}) {
  const { color = BRAND.t3 } = opts;
  return {
    fontFamily: BRAND.fontMono,
    fontSize: 10,
    color,
    fontWeight: 600,
    letterSpacing: ".06em",
    textTransform: "uppercase",
  };
}

function formatTime(iso) {
  try {
    const d = new Date(iso);
    const pad = (n) => String(n).padStart(2, "0");
    return `${pad(d.getHours())}:${pad(d.getMinutes())}:${pad(d.getSeconds())}`;
  } catch { return iso; }
}


function ChartCard({ title, children, accent = BRAND.primary }) {
  return (
    <div style={{ background: BRAND.bg2, border: `1px solid ${BRAND.b0}`, borderRadius: 10, padding: "13px 15px" }}>
      <TermLabel label={title} iconColor={accent} style={{ ...sectionHeadingStyle({ size: "lg", color: BRAND.heading, marginBottom: 12 }) }} />
      {children}
    </div>
  );
}

function SignalDot({ status }) {
  const color = status === "GREEN" ? BRAND.green : status === "YELLOW" ? BRAND.amber : BRAND.red;
  return <div style={{ width: 7, height: 7, borderRadius: "50%", background: color, boxShadow: `0 0 6px ${color}`, flexShrink: 0 }} />;
}

/* ─── Modal shell — used by both new cards ──────────────────────────── */
function Modal({ open, onClose, accent = BRAND.primary, title, eyebrow, children }) {
  if (!open) return null;
  return (
    <div
      role="dialog"
      aria-modal="true"
      onClick={onClose}
      style={{
        position: "fixed", inset: 0, zIndex: 1000,
        background: "rgba(0,0,0,.55)",
        display: "flex", alignItems: "center", justifyContent: "center",
        padding: 24,
      }}>
      <div
        onClick={(e) => e.stopPropagation()}
        style={{
          width: "min(560px, 100%)", maxHeight: "85vh", overflowY: "auto",
          background: BRAND.bg1, border: `1px solid ${BRAND.b0}`,
          borderTop: `3px solid ${accent}`,
          borderRadius: 12, padding: "18px 20px",
          boxShadow: "0 24px 60px rgba(0,0,0,.45)",
          display: "flex", flexDirection: "column", gap: 12,
        }}>
        <div style={{
          display: "flex", alignItems: "flex-start", gap: 12,
          paddingBottom: 12, borderBottom: `1px solid ${BRAND.b0}`,
        }}>
          <div style={{ flex: 1, minWidth: 0 }}>
            {eyebrow && (
              <div style={{
                display: "inline-flex", alignItems: "center", gap: 6,
                fontFamily: BRAND.fontMono, fontSize: 9, color: accent,
                letterSpacing: ".14em", textTransform: "uppercase",
                marginBottom: 6,
              }}>
                <span style={{
                  width: 5, height: 5, borderRadius: "50%", background: accent,
                }}/>
                {eyebrow}
              </div>
            )}
            <div style={{
              fontFamily: BRAND.fontDisplay, fontSize: 17, fontWeight: 700,
              color: BRAND.heading, lineHeight: 1.3, letterSpacing: "-.01em",
              wordBreak: "break-word",
            }}>{title}</div>
          </div>
          <button
            onClick={onClose}
            title="Close"
            style={{
              width: 30, height: 30, borderRadius: 8, background: "transparent",
              border: `1px solid ${BRAND.b0}`, color: BRAND.t2, cursor: "pointer",
              fontFamily: BRAND.fontMono, fontSize: 16, lineHeight: 1, flexShrink: 0,
              display: "inline-flex", alignItems: "center", justifyContent: "center",
            }}>×</button>
        </div>
        {children}
      </div>
    </div>
  );
}

/* ─── Overall Tab ───────────────────────────────────────────────────── */

const SUB_SERVICES_DATA = {
  Azure: {
    q4Snapshot: [
      { name: "Q3 2026 YoY Growth", value: 31, unit: "%", color: BRAND.food },
      { name: "AI Lift Contribution", value: 16, unit: "pts", color: BRAND.car },
    ],
    kpis: [
      { label: "YoY Constant Currency Growth", value: "+31%" },
      { label: "AI Point Lift", value: "+16 points" },
      { label: "Cloud Margin", value: "~67%" }
    ],
    explanation: "Azure revenue growth continues to meet high expectations, primarily driven by a 16-point lift from AI services. The ongoing scaling of AI infrastructure is placing slight pressure on gross margins, but absolute revenue scales tremendously."
  },
  Office: {
    q4Snapshot: [
      { name: "Q3 2026 Paid Seats YoY", value: 8, unit: "%", color: BRAND.food },
      { name: "Revenue Growth YoY", value: 14, unit: "%", color: BRAND.car },
    ],
    kpis: [
      { label: "Paid Seats Growth", value: "+8%" },
      { label: "Revenue Growth", value: "+14%" },
      { label: "E5 Adoption", value: "Accelerating" }
    ],
    explanation: "Office 365 Commercial revenue grew 14%, fueled by continued momentum in E5 upgrades and a solid 8% growth in paid seats. Copilot adoption among enterprise customers is beginning to contribute to ARPU expansion."
  },
  Xbox: {
    q4Snapshot: [
      { name: "Q3 2026 Gaming YoY", value: 51, unit: "%", color: BRAND.food },
      { name: "Xbox Content YoY", value: 62, unit: "%", color: BRAND.car },
    ],
    kpis: [
      { label: "Gaming Revenue Growth", value: "+51%" },
      { label: "Content & Services Growth", value: "+62%" },
      { label: "Hardware Growth", value: "-31%" }
    ],
    explanation: "Gaming revenue surged 51% YoY, heavily driven by the Activision Blizzard acquisition. Xbox content and services revenue grew 62%, offsetting a sharp decline in console hardware sales as the cycle matures."
  }
};

function SubServiceTab({ service }) {
  const data = SUB_SERVICES_DATA[service];
  if (!data) return null;

  return (
    <div style={{ padding: "20px 24px", display: "flex", flexDirection: "column", gap: 16, height: "100%", overflowY: "auto" }}>
      <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between" }}>
        <div>
          <h1 style={{ fontFamily: BRAND.fontDisplay, fontSize: 20, fontWeight: 800, color: BRAND.heading }}>{service}</h1>
          <p style={{ fontFamily: BRAND.fontMono, fontSize: 11, color: BRAND.t2, letterSpacing: ".08em", fontWeight: 600 }}>SUB-SERVICE METRICS · Q3 2026</p>
        </div>
      </div>
      <div style={{ display: "grid", gridTemplateColumns: "2fr 1fr", gap: 16 }}>
        <ChartCard title={`${service} Growth Snapshot`} accent={BRAND.t1}>
          <ResponsiveContainer width="100%" height={240}>
            <BarChart data={data.q4Snapshot} layout="vertical" margin={{ left: 0, right: 30, top: 10, bottom: 0 }}>
              <XAxis type="number" tick={TICK} axisLine={false} tickLine={false} />
              <YAxis dataKey="name" type="category" tick={TICK} axisLine={false} tickLine={false} width={130} />
              <Tooltip content={<CT />} />
              <Bar dataKey="value" name="Value" radius={[0, 4, 4, 0]}>
                {data.q4Snapshot.map((p) => <Cell key={p.name} fill={p.color} />)}
              </Bar>
            </BarChart>
          </ResponsiveContainer>
        </ChartCard>
        <div style={{ display: "flex", flexDirection: "column", gap: 16 }}>
          {data.kpis.map((kpi, i) => (
             <div key={i} style={{ background: BRAND.bg2, border: `1px solid ${BRAND.b0}`, padding: 16, borderRadius: 10 }}>
               <div style={{ fontFamily: BRAND.fontMono, fontSize: 10, color: BRAND.t1, textTransform: "uppercase" }}>{kpi.label}</div>
               <div style={{ fontSize: 24, fontWeight: 700, color: BRAND.heading, marginTop: 4 }}>{kpi.value}</div>
             </div>
          ))}
        </div>
      </div>
      <div style={{ background: BRAND.bg2, border: `1px solid ${BRAND.b0}`, padding: 16, borderRadius: 10 }}>
        <div style={{ fontFamily: BRAND.fontMono, fontSize: 11, color: BRAND.t2, letterSpacing: ".04em", marginBottom: 8 }}>AI ANALYSIS</div>
        <div style={{ fontSize: 13, lineHeight: 1.65, color: BRAND.t0 }}>{data.explanation}</div>
      </div>
    </div>
  );
}

/* ─── Overall Tab ─── */

function OverallTab({ setActiveTab }) {
  const [expanded, setExpanded] = useState({ food: false, car: false, pay: false });
  /* Local state for the two new popups + per-action "request sent" feedback.
     `requested` is a Set-like map so the CTA shows confirmation after click. */
  const [ceoOpenId, setCeoOpenId] = useState(null);
  const [recentOpenId, setRecentOpenId] = useState(null);
  const [requested, setRequested] = useState({});

  /* CEO Action Items: first two rows are dynamic (LLM-generated from
     dashboard signals, cached in sample_data.json on the backend); the
     third stays as the hardcoded backlog row. We optimistically
     render the fallback so the card never flashes empty, then swap in
     the fetched payload on arrival. The header ↻ button regenerates
     via POST ?refresh=1 (the only path that hits the LLM); a backend
     failure leaves whatever rows are already on screen in place. */
  const [ceoActions, setCeoActions] = useState(CEO_ACTIONS_FALLBACK);
  const [ceoRefreshing, setCeoRefreshing] = useState(false);

  const loadCeoActions = async (refresh = false) => {
    if (refresh) setCeoRefreshing(true);
    try {
      const url = CEO_ACTIONS_API + (refresh ? "?refresh=1" : "");
      const r = await fetch(url, { method: "POST" });
      if (!r.ok) return;
      const body = await r.json();
      const items = Array.isArray(body?.items) ? body.items : [];
      if (items.length < 2) return;
      setCeoActions([
        { ...items[0], id: "ceo-1" },
        { ...items[1], id: "ceo-2" },
        CEO_ACTION_STATIC_TAIL,
      ]);
    } catch {
      /* leave current rows in place */
    } finally {
      if (refresh) setCeoRefreshing(false);
    }
  };

  useEffect(() => { loadCeoActions(false); }, []);

  const toggle = (key) => setExpanded(p => ({ ...p, [key]: !p[key] }));

  const ceoOpen = ceoActions.find(a => a.id === ceoOpenId);
  const recentOpen = RECENT_ACTIONS.find(a => a.id === recentOpenId);

  const summaryKpis = [
    { label: "Total Revenue",    value: fmt(last(OVERALL_DATA.gmv),     "usdm"), arr: OVERALL_DATA.gmv,     type: "usd",  accent: BRAND.primary  },
    { label: "Net Revenue",  value: fmt(last(OVERALL_DATA.revenue),  "usdm"), arr: OVERALL_DATA.revenue,  type: "usd",  accent: BRAND.t1    },
    { label: "OP INCOME",       value: fmt(last(OVERALL_DATA.ebitda),   "usdm"), arr: OVERALL_DATA.ebitda,   type: "usd",  accent: BRAND.green  },
    {
      label: "Profit / Loss %",
      value: fmt(last(OVERALL_DATA.profitLossPct), "pct"),
      calculation: "$43.2B Gross Profit / $61.9B Revenue",
      arr: OVERALL_DATA.profitLossPct,
      type: "pct",
      accent: BRAND.amber,
    },
    {
      // COMMERCIAL CLOUD = Monthly Transacting Users (in millions). Sits directly to
      // the left of the live <CustomerSatisfactionCard/> so the row
      // reads as "user economics" (Profit %, COMMERCIAL CLOUD, Satisfaction).
      label: "COMMERCIAL CLOUD",
      value: fmt(last(OVERALL_DATA.mtus), "m"),
      arr: OVERALL_DATA.mtus,
      type: "m",
      accent: BRAND.pay,
    },
  ];

  const verticals = [
    {
      key: "food", tab: "Intelligent Cloud", color: BRAND.food,
      icon: "trendingUp",
      summary: [
        { label: "REVENUE",    value: fmt(last(CLOUD_DATA.gmv), "usdm")    },
        { label: "Azure Revenue", value: fmt(last(CLOUD_DATA.revenue), "usdm") },
        { label: "Op Margin", value: fmt(last(CLOUD_DATA.ebitdaMargin), "pct") },
      ],
      signal: last(CLOUD_DATA.ebitdaMargin) >= 0.02 ? "GREEN" : "YELLOW",
      signalLabel: "Margin expanding",
      chartData: toChart(CLOUD_DATA.gmv),
      chartColor: BRAND.food,
      chartName: "Revenue $B",
    },
    {
      key: "car", tab: "Productivity", color: BRAND.car,
      icon: "briefcase",
      summary: [
        { label: "REVENUE",  value: fmt(last(PRODUCTIVITY_DATA.gmv), "usdm") },
        { label: "Office 365 Rev",   value: fmt(last(PRODUCTIVITY_DATA.revenue),  "usdm") },
        { label: "Op Margin",  value: fmt(last(PRODUCTIVITY_DATA.ebitdaMargin), "pct") },
      ],
      signal: qoq(PRODUCTIVITY_DATA.revenue) >= 0 ? "GREEN" : "YELLOW",
      signalLabel: "Revenue growing",
      chartData: toChart(PRODUCTIVITY_DATA.gmv),
      chartColor: BRAND.car,
      chartName: "Revenue $B",
    },
    {
      key: "pay", tab: "Personal Computing", color: BRAND.pay,
      icon: "gear",
      summary: [
        { label: "Revenue",         value: fmt(last(COMPUTING_DATA.revenue),         "usdm")  },
        { label: "Backlog", value: fmt(last(COMPUTING_DATA.loanBook), "usdm")    },
        { label: "Op Margin", value: fmt(last(COMPUTING_DATA.ebitdaMargin), "pct")  },
      ],
      signal: qoq(COMPUTING_DATA.ebitda) >= 0 ? "GREEN" : "YELLOW",
      signalLabel: "Loss narrowing",
      chartData: toChart(COMPUTING_DATA.revenue),
      chartColor: BRAND.pay,
      chartName: "Revenue $B",
    },
  ];

  return (
    <div style={{ padding: "22px 24px", display: "flex", flexDirection: "column", gap: 20, overflowY: "auto", height: "100%" }}>
      {/* Header */}
      <div>
        <h1 style={{ fontFamily: BRAND.fontDisplay, fontSize: 20, fontWeight: 800, color: BRAND.heading, letterSpacing: "-.02em" }}>Microsoft Overall Financials</h1>
        <p style={{ fontFamily: BRAND.fontMono, fontSize: 11, color: BRAND.t2, letterSpacing: ".08em", fontWeight: 600, marginTop: 3 }}>MICROSOFT · ALL SEGMENTS · Q3 2026</p>
      </div>

      {/* Summary KPIs — two blocks:
            Block 1 (3-col grid): Total Revenue · Net Revenue · OP INCOME  (financial top-line)
            Block 2 (2-col grid): left column = Profit/Loss% stacked above COMMERCIAL CLOUD;
                                  right column = full-height CustomerSatisfactionCard
                                  matching the height of both stacked KPIs. */}
      <div style={{ display: "grid", gridTemplateColumns: "repeat(3, 1fr)", gap: 10 }}>
        {summaryKpis.slice(0, 3).map(k => (
          <KpiCard key={k.label} {...k} />
        ))}
      </div>

      <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 10, alignItems: "stretch" }}>
        <div style={{ display: "flex", flexDirection: "column", gap: 10 }}>
          <KpiCard {...summaryKpis[3]} /> {/* Profit / Loss % */}
          <KpiCard {...summaryKpis[4]} /> {/* COMMERCIAL CLOUD */}
        </div>
        <CustomerSatisfactionCard/>
      </div>

      {/* Revenue trend + Revenue split */}
      <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 10 }}>
        <ChartCard title="Group Revenue Trend ($B)">
          <ResponsiveContainer width="100%" height={130}>
            <AreaChart data={toChart(OVERALL_DATA.gmv)}>
              <defs>
                <linearGradient id="gmvGrad" x1="0" y1="0" x2="0" y2="1">
                  <stop offset="5%" stopColor={BRAND.primary} stopOpacity={0.25} />
                  <stop offset="95%" stopColor={BRAND.primary} stopOpacity={0} />
                </linearGradient>
              </defs>
              <XAxis dataKey="m" tick={TICK} axisLine={false} tickLine={false} />
              <YAxis tick={TICK} axisLine={false} tickLine={false} domain={["auto", "auto"]} />
              <Tooltip content={<CT />} />
              <Area type="monotone" dataKey="v" name="Revenue $B" stroke={BRAND.primary} strokeWidth={2} fill="url(#gmvGrad)" dot={false} />
            </AreaChart>
          </ResponsiveContainer>
        </ChartCard>

        <ChartCard title="Revenue by Vertical ($M)">
          <div style={{ display: "flex", alignItems: "center", height: 130 }}>
            <ResponsiveContainer width="55%" height={130}>
              <PieChart>
                <Pie data={OVERALL_DATA.revenueByVertical} dataKey="value" cx="50%" cy="50%" outerRadius={50} innerRadius={28} paddingAngle={3}>
                  {OVERALL_DATA.revenueByVertical.map((e, i) => <Cell key={i} fill={e.color} />)}
                </Pie>
                <Tooltip content={<CT />} />
              </PieChart>
            </ResponsiveContainer>
            <div style={{ display: "flex", flexDirection: "column", gap: 8, flex: 1 }}>
              {OVERALL_DATA.revenueByVertical.map(v => (
                <div key={v.name} style={{ display: "flex", alignItems: "center", gap: 7 }}>
                  <div style={{ width: 8, height: 8, borderRadius: 2, background: v.color, flexShrink: 0 }} />
                  <span style={{ fontFamily: BRAND.fontMono, fontSize: 9, color: BRAND.t1 }}>{v.name}</span>
                  <span style={{ fontFamily: BRAND.fontMono, fontSize: 9, color: BRAND.t0, marginLeft: "auto" }}>${v.value}M</span>
                </div>
              ))}
            </div>
          </div>
        </ChartCard>
      </div>

      {/* Expandable Vertical Cards */}
      <div style={{ display: "flex", flexDirection: "column", gap: 8 }}>
        <div style={sectionHeadingStyle({ size: "lg", color: BRAND.heading, marginBottom: 4 })}>Vertical Breakdown</div>

        {verticals.map(v => (
          <div key={v.key} style={{
            background: BRAND.bg2, border: `1px solid ${BRAND.b0}`,
            borderLeft: `3px solid ${v.color}`, borderRadius: 10, overflow: "visible",
            transition: "all .2s"
          }}>
            {/* Row header — always visible */}
            <div
              style={{ display: "flex", alignItems: "center", gap: 10, padding: "14px 18px", cursor: "pointer", userSelect: "none" }}
              onClick={() => toggle(v.key)}
            >
              <span style={{ display: "inline-flex", alignItems: "center", color: v.color }}>{v.icon ? ICON_MAP[v.icon]?.(20) : null}</span>
              <span style={{ fontSize: 14, fontWeight: 700, color: BRAND.heading, minWidth: 90 }}>{v.tab}</span>

              {/* Summary pills */}
              <div style={{ display: "flex", gap: 8, flex: 1 }}>
                {v.summary.map(s => (
                  <div key={s.label} style={{ background: BRAND.bg3, border: `1px solid ${BRAND.b1}`, borderRadius: 6, padding: "4px 10px" }}>
                    <TermLabel label={s.label} iconColor={v.color} style={{ fontFamily: BRAND.fontMono, fontSize: 9, color: BRAND.t2 }} />
                    <span style={{ fontFamily: BRAND.fontMono, fontSize: 9, color: BRAND.t2 }}> </span>
                    <span style={{ fontFamily: BRAND.fontMono, fontSize: 10, color: BRAND.t0, fontWeight: 700 }}>{s.value}</span>
                  </div>
                ))}
              </div>

              {/* Signal */}
              <div style={{ display: "flex", alignItems: "center", gap: 5 }}>
                <SignalDot status={v.signal} />
                <span style={{ fontFamily: BRAND.fontMono, fontSize: 9, color: BRAND.t1 }}>{v.signalLabel}</span>
              </div>

              {/* Jump button */}
              <button
                onClick={(e) => { e.stopPropagation(); setActiveTab(v.tab); }}
                style={{
                  background: v.color + "22", border: `1px solid ${v.color}44`,
                  borderRadius: 6, padding: "5px 12px",
                  fontFamily: BRAND.fontMono, fontSize: 9, color: v.color,
                  cursor: "pointer", letterSpacing: ".06em", whiteSpace: "nowrap"
                }}
              >
                VIEW FULL →
              </button>

              {/* Expand chevron */}
              <span style={{ color: BRAND.t2, fontSize: 12, transition: "transform .2s", transform: expanded[v.key] ? "rotate(180deg)" : "rotate(0deg)" }}>▾</span>
            </div>

            {/* Expanded detail */}
            {expanded[v.key] && (
              <div style={{ borderTop: `1px solid ${BRAND.b0}`, padding: "14px 18px 18px", display: "grid", gridTemplateColumns: "1fr 1fr", gap: 14 }}>
                <div>
                  <div style={{ fontFamily: BRAND.fontMono, fontSize: 9, color: BRAND.t2, letterSpacing: ".1em", marginBottom: 8, textTransform: "uppercase" }}>6-Month Trend</div>
                  <ResponsiveContainer width="100%" height={110}>
                    <AreaChart data={v.chartData}>
                      <defs>
                        <linearGradient id={`grad_${v.key}`} x1="0" y1="0" x2="0" y2="1">
                          <stop offset="5%" stopColor={v.chartColor} stopOpacity={0.2} />
                          <stop offset="95%" stopColor={v.chartColor} stopOpacity={0} />
                        </linearGradient>
                      </defs>
                      <XAxis dataKey="m" tick={TICK} axisLine={false} tickLine={false} />
                      <YAxis tick={TICK} axisLine={false} tickLine={false} domain={["auto", "auto"]} />
                      <Tooltip content={<CT />} />
                      <Area type="monotone" dataKey="v" name={v.chartName} stroke={v.chartColor} strokeWidth={2} fill={`url(#grad_${v.key})`} dot={false} />
                    </AreaChart>
                  </ResponsiveContainer>
                </div>
                <div style={{ display: "flex", flexDirection: "column", justifyContent: "center", gap: 10 }}>
                  {v.summary.map(s => (
                    <div key={s.label} style={{ display: "flex", justifyContent: "space-between", borderBottom: `1px solid ${BRAND.b0}`, paddingBottom: 8 }}>
                      <TermLabel label={s.label} iconColor={v.color} style={{ fontFamily: BRAND.fontMono, fontSize: 10, color: BRAND.t2 }} />
                      <span style={{ fontFamily: BRAND.fontMono, fontSize: 12, color: BRAND.t0, fontWeight: 700 }}>{s.value}</span>
                    </div>
                  ))}
                  <button
                    onClick={() => setActiveTab(v.tab)}
                    style={{
                      marginTop: 6, background: v.color, border: "none", borderRadius: 8,
                      padding: "8px 0", fontFamily: BRAND.fontMono, fontSize: 10, color: "#fff",
                      cursor: "pointer", fontWeight: 700, letterSpacing: ".08em"
                    }}
                  >
                    OPEN {v.tab === "Overall" || v.tab === "Microsoft Overall Financials" ? "MICROSOFT OVERALL FINANCIALS" : v.tab.toUpperCase() + " DASHBOARD"} →
                  </button>
                </div>
              </div>
            )}
          </div>
        ))}
      </div>

      {/* CEO Action Items + Recent Actions */}
      <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 10 }}>
        {/* ── CEO Action Items ─────────────────────────────────────────── */}
        <div style={{
          background: BRAND.bg2, border: `1px solid ${BRAND.b0}`,
          borderRadius: 10, padding: "13px 15px",
          display: "flex", flexDirection: "column", gap: 10,
        }}>
          <div style={{ display: "flex", alignItems: "center", gap: 10 }}>
            <span style={sectionHeadingStyle({ size: "lg", color: BRAND.heading })}>
              CEO Action Items · Today
            </span>
            <span style={{ ...metaBadgeStyle(), marginLeft: "auto" }}>
              {ceoActions.length} OPEN
            </span>
            <button
              type="button"
              onClick={() => loadCeoActions(true)}
              disabled={ceoRefreshing}
              title={ceoRefreshing
                ? "Regenerating…"
                : "Regenerate the top 2 action items from current dashboard signals"}
              style={iconBtnStyle(ceoRefreshing)}
            >
              <span style={{
                display: "inline-block",
                animation: ceoRefreshing ? "satref-spin .9s linear infinite" : "none",
              }}>↻</span>
            </button>
          </div>

          {ceoActions.map(a => {
            const pColor = PRIORITY_COLOR[a.priority];
            const hasCfo = !!a.cfoComment;
            return (
              <button
                key={a.id}
                type="button"
                onClick={() => setCeoOpenId(a.id)}
                title={hasCfo ? "View CFO comment + AI analysis" : "View AI recommendation"}
                style={{
                  display: "flex", alignItems: "center", gap: 12,
                  padding: "11px 13px", background: BRAND.bg1,
                  border: `1px solid ${BRAND.b0}`,
                  borderLeft: `3px solid ${pColor}`,
                  borderRadius: 8, cursor: "pointer", textAlign: "left",
                  transition: "border-color .15s, transform .15s, background .15s",
                }}
                onMouseEnter={e => {
                  e.currentTarget.style.borderColor = BRAND.b2;
                  e.currentTarget.style.borderLeftColor = pColor;
                  e.currentTarget.style.transform = "translateY(-1px)";
                }}
                onMouseLeave={e => {
                  e.currentTarget.style.borderColor = BRAND.b0;
                  e.currentTarget.style.borderLeftColor = pColor;
                  e.currentTarget.style.transform = "";
                }}>
                {/* Priority pill — visually parallel to the DONE/REVIEW
                    chips on the Recent Actions card next to it. */}
                <span style={{
                  display: "inline-flex", alignItems: "center", gap: 5,
                  padding: "3px 9px", borderRadius: 12,
                  background: `${pColor}18`, border: `1px solid ${pColor}55`,
                  fontFamily: BRAND.fontMono, fontSize: 8, color: pColor,
                  letterSpacing: ".1em", textTransform: "uppercase",
                  flexShrink: 0, whiteSpace: "nowrap",
                }}>
                  <span style={{ width: 5, height: 5, borderRadius: "50%", background: pColor }}/>
                  {a.priority}
                </span>

                <span style={{
                  flex: 1, minWidth: 0,
                  fontFamily: BRAND.fontUi, fontSize: 12.5, color: BRAND.t0,
                  lineHeight: 1.45,
                }}>{a.text}</span>

                {/* Affordance chip — same height as the priority pill,
                    colour-coded to whether a CFO comment is attached. */}
                <span style={{
                  display: "inline-flex", alignItems: "center", gap: 5,
                  padding: "3px 8px", borderRadius: 12,
                  background: hasCfo ? `${BRAND.primary}18` : `${BRAND.amber}18`,
                  border: `1px solid ${hasCfo ? `${BRAND.primary}55` : `${BRAND.amber}55`}`,
                  fontFamily: BRAND.fontMono, fontSize: 8,
                  color: hasCfo ? BRAND.primary : BRAND.amber,
                  letterSpacing: ".1em", textTransform: "uppercase",
                  flexShrink: 0, whiteSpace: "nowrap",
                }}>
                  <svg width="10" height="10" viewBox="0 0 16 16" fill="none" aria-hidden>
                    <path d="M2 4a1 1 0 0 1 1-1h10a1 1 0 0 1 1 1v6a1 1 0 0 1-1 1H6l-3 2.5V11H3a1 1 0 0 1-1-1V4z"
                          stroke="currentColor" strokeWidth="1.6" strokeLinejoin="round"/>
                  </svg>
                  {hasCfo ? "CFO" : "AI"}
                </span>
              </button>
            );
          })}
        </div>

        {/* ── Recent Actions ───────────────────────────────────────────── */}
        <div style={{
          background: BRAND.bg2, border: `1px solid ${BRAND.b0}`,
          borderRadius: 10, padding: "13px 15px",
          display: "flex", flexDirection: "column", gap: 10,
        }}>
          <div style={{ display: "flex", alignItems: "center", gap: 10 }}>
            <span style={sectionHeadingStyle({ size: "lg", color: BRAND.heading })}>
              Recent Actions
            </span>
            <span style={{ ...metaBadgeStyle(), marginLeft: "auto" }}>
              Last 7 days
            </span>
          </div>

          {RECENT_ACTIONS.map(a => {
            const st = STATUS_STYLE[a.status] || STATUS_STYLE.completed;
            return (
              <button
                key={a.id}
                type="button"
                onClick={() => setRecentOpenId(a.id)}
                style={{
                  display: "flex", alignItems: "center", gap: 10,
                  padding: "10px 11px", background: BRAND.bg1,
                  border: `1px solid ${BRAND.b0}`, borderRadius: 8,
                  cursor: "pointer", textAlign: "left",
                  transition: "border-color .15s, transform .15s",
                }}
                onMouseEnter={e => {
                  e.currentTarget.style.borderColor = BRAND.b2;
                  e.currentTarget.style.transform = "translateY(-1px)";
                }}
                onMouseLeave={e => {
                  e.currentTarget.style.borderColor = BRAND.b0;
                  e.currentTarget.style.transform = "";
                }}>
                <span style={{
                  display: "inline-flex", alignItems: "center", gap: 5,
                  padding: "3px 8px", borderRadius: 12,
                  background: `${st.dot}18`, border: `1px solid ${st.dot}55`,
                  fontFamily: BRAND.fontMono, fontSize: 8, color: st.dot,
                  letterSpacing: ".1em", flexShrink: 0,
                }}>
                  <span style={{ width: 5, height: 5, borderRadius: "50%", background: st.dot }}/>
                  {st.label}
                </span>
                <span style={{
                  flex: 1, minWidth: 0,
                  fontFamily: BRAND.fontUi, fontSize: 12, color: BRAND.t0, lineHeight: 1.4,
                }}>{a.text}</span>
                <span style={{
                  fontFamily: BRAND.fontMono, fontSize: 9, color: BRAND.t3,
                  letterSpacing: ".08em", flexShrink: 0,
                }}>{a.timestamp}</span>
              </button>
            );
          })}
        </div>
      </div>

      {/* ── CEO Action Item modal ────────────────────────────────────── */}
      <Modal
        open={!!ceoOpen}
        onClose={() => setCeoOpenId(null)}
        accent={ceoOpen ? PRIORITY_COLOR[ceoOpen.priority] : BRAND.primary}
        eyebrow={ceoOpen ? `${ceoOpen.priority} priority` : ""}
        title={ceoOpen?.text || ""}
      >
        {ceoOpen?.cfoComment ? (
          <>
            <div style={{
              background: BRAND.bg2, border: `1px solid ${BRAND.b0}`,
              borderLeft: `3px solid ${BRAND.primary}`, borderRadius: 8,
              padding: "12px 14px",
            }}>
              <div style={{
                display: "inline-flex", alignItems: "center", gap: 6,
                ...sectionHeadingStyle({ size: "md", accent: BRAND.primary, marginBottom: 8 }),
              }}>
                <span style={{
                  width: 6, height: 6, borderRadius: "50%", background: BRAND.primary,
                }}/>
                CFO Comment
              </div>
              <div style={{
                fontFamily: BRAND.fontUi, fontSize: 13, color: BRAND.t0, lineHeight: 1.6,
              }}>{ceoOpen.cfoComment}</div>
            </div>

            <div style={{
              background: BRAND.bg2, border: `1px solid ${BRAND.b0}`,
              borderLeft: `3px solid ${BRAND.pay}`, borderRadius: 8,
              padding: "12px 14px",
            }}>
              <div style={{
                display: "inline-flex", alignItems: "center", gap: 6,
                ...sectionHeadingStyle({ size: "md", accent: BRAND.pay, marginBottom: 8 }),
              }}>
                <span style={{ display: "inline-flex", color: BRAND.pay }}>
                  <svg width="12" height="12" viewBox="0 0 16 16" fill="none" aria-hidden>
                    <path
                      d="M8 1.5l1.1 4.0L13 6.6 9.1 7.7 8 11.7 6.9 7.7 3 6.6l3.9-1.1L8 1.5z"
                      fill="currentColor"
                      opacity=".95"
                    />
                    <path
                      d="M13.5 1.8l.4 1.5 1.5.4-1.5.4-.4 1.5-.4-1.5-1.5-.4 1.5-.4.4-1.5z"
                      fill="currentColor"
                      opacity=".55"
                    />
                  </svg>
                </span>
                AI Analysis
              </div>

              <div style={{
                fontFamily: BRAND.fontUi, fontSize: 13, color: BRAND.t0, lineHeight: 1.6,
              }}>{ceoOpen.aiAnalysis || "Open the chat for deeper analysis and follow-ups."}</div>

              <div style={{
                marginTop: 10,
                fontFamily: BRAND.fontUi, fontSize: 11,
                color: BRAND.t2, lineHeight: 1.45, fontStyle: "italic",
              }}>
                AI-generated answers are suggestive recommendations. Please consult the CFO team before using.
              </div>

              <button
                  type="button"
                  onClick={() => {
                    if (!ceoOpen) return;
                    const context = [
                      `CEO action: ${ceoOpen.text}`,
                      `Priority: ${ceoOpen.priority}`,
                      "",
                      "CFO comment:",
                      ceoOpen.cfoComment,
                      "",
                      "AI analysis (summary):",
                      ceoOpen.aiAnalysis || "(not available)",
                      "",
                      "Please provide deeper analysis (ROI, risks, KPIs to track, and a 30-day checkpoint plan).",
                      "Then propose 3 follow-up questions to validate assumptions.",
                    ].join("\n");
                    onSendToChat?.(context);
                  }}
                  style={{
                    marginTop: 10,
                    width: "100%",
                    background: `${BRAND.pay}18`,
                    border: `1px solid ${BRAND.pay}55`,
                    borderRadius: 8,
                    padding: "9px 0",
                    fontFamily: BRAND.fontMono,
                    fontSize: 10,
                    fontWeight: 700,
                    letterSpacing: ".08em",
                    color: BRAND.pay,
                    cursor: "pointer",
                  }}
                >
                MORE ANALYSIS →
              </button>
            </div>
          </>
        ) : ceoOpen ? (
          <div style={{
            background: BRAND.bg2, border: `1px solid ${BRAND.b0}`,
            borderLeft: `3px solid ${BRAND.amber}`, borderRadius: 8,
            padding: "11px 13px",
          }}>
            <div style={{
              display: "inline-flex", alignItems: "center", gap: 6,
              ...sectionHeadingStyle({ size: "md", accent: BRAND.amber, marginBottom: 8 }),
            }}>
              <span style={{
                width: 6, height: 6, borderRadius: "50%", background: BRAND.amber,
              }}/>
              AI Recommendation · No CFO comment yet
            </div>
            <div style={{
              fontFamily: BRAND.fontUi, fontSize: 13, color: BRAND.t0, lineHeight: 1.6,
            }}>{ceoOpen.aiRecommendation}</div>
          </div>
        ) : null}

        <button
          type="button"
          onClick={() => {
            if (!ceoOpen) return;
            setRequested(r => ({ ...r, [ceoOpen.id]: true }));
          }}
          disabled={!ceoOpen || requested[ceoOpen?.id]}
          style={{
            marginTop: 4, padding: "10px 0", borderRadius: 8,
            background: requested[ceoOpen?.id] ? BRAND.bg3 : BRAND.primary,
            border: `1px solid ${requested[ceoOpen?.id] ? BRAND.b1 : BRAND.primary}`,
            color: requested[ceoOpen?.id] ? BRAND.t1 : "#fff",
            fontFamily: BRAND.fontMono, fontSize: 10, fontWeight: 700,
            letterSpacing: ".08em",
            cursor: requested[ceoOpen?.id] ? "default" : "pointer",
          }}>
          {requested[ceoOpen?.id]
            ? "✓ REQUEST SENT TO CFO"
            : ceoOpen?.cfoComment
              ? "REQUEST CFO APPROVAL →"
              : "REQUEST CFO COMMENT →"}
        </button>
      </Modal>

      {/* ── Recent Action detail modal ───────────────────────────────── */}
      <Modal
        open={!!recentOpen}
        onClose={() => setRecentOpenId(null)}
        accent={recentOpen ? STATUS_STYLE[recentOpen.status]?.dot || BRAND.primary : BRAND.primary}
        eyebrow={recentOpen ? `${STATUS_STYLE[recentOpen.status]?.label || "ACTION"} · ${recentOpen.timestamp}` : ""}
        title={recentOpen?.text || ""}
      >
        {recentOpen && (
          <>
            <div>
              <div style={sectionHeadingStyle({ size: "md", marginBottom: 6 })}>Insight</div>
              <div style={{
                fontFamily: BRAND.fontUi, fontSize: 13, color: BRAND.t0, lineHeight: 1.55,
              }}>{recentOpen.insight}</div>
            </div>

            <div>
              <div style={sectionHeadingStyle({ size: "md", marginBottom: 6 })}>Description</div>
              <div style={{
                fontFamily: BRAND.fontUi, fontSize: 13, color: BRAND.t1, lineHeight: 1.6,
              }}>{recentOpen.description}</div>
            </div>

            <div>
              <div style={sectionHeadingStyle({ size: "md", marginBottom: 6 })}>Status</div>
              <span style={{
                display: "inline-flex", alignItems: "center", gap: 6,
                padding: "3px 10px", borderRadius: 12,
                background: `${STATUS_STYLE[recentOpen.status]?.dot}18`,
                border: `1px solid ${STATUS_STYLE[recentOpen.status]?.dot}55`,
                fontFamily: BRAND.fontMono, fontSize: 9,
                color: STATUS_STYLE[recentOpen.status]?.dot,
                letterSpacing: ".1em",
              }}>
                <span style={{
                  width: 5, height: 5, borderRadius: "50%",
                  background: STATUS_STYLE[recentOpen.status]?.dot,
                }}/>
                {STATUS_STYLE[recentOpen.status]?.label}
              </span>
            </div>

            <div style={{
              background: BRAND.bg2, border: `1px solid ${BRAND.b0}`,
              borderLeft: `3px solid ${BRAND.pay}`, borderRadius: 8,
              padding: "11px 13px",
            }}>
              <div style={{
                display: "inline-flex", alignItems: "center", gap: 6,
                ...sectionHeadingStyle({ size: "md", accent: BRAND.pay, marginBottom: 8 }),
              }}>
                <span style={{ width: 6, height: 6, borderRadius: "50%", background: BRAND.pay }}/>
                AI Analysis
              </div>
              <div style={{
                fontFamily: BRAND.fontUi, fontSize: 13, color: BRAND.t0, lineHeight: 1.6,
              }}>{recentOpen.aiAnalysis}</div>
            </div>
          </>
        )}
      </Modal>
    </div>
  );
}

/* ─── Intelligent Cloud Tab ────────────────────────────────────────────────── */
function CloudTab({ onSendToChat } = {}) {
  const kpis = [
    { label: "REVENUE",             value: fmt(last(CLOUD_DATA.gmv),           "usdm"), arr: CLOUD_DATA.gmv,          type: "usd",  accent: BRAND.food  },
    { label: "Azure Revenue",       value: fmt(last(CLOUD_DATA.revenue),       "usdm"), arr: CLOUD_DATA.revenue,      type: "usd",  accent: BRAND.t1    },
    { label: "OP INCOME",           value: fmt(last(CLOUD_DATA.ebitda),        "usdm"), arr: CLOUD_DATA.ebitda,       type: "usd",  accent: BRAND.green },
    { label: "Op Margin",           value: fmt(last(CLOUD_DATA.ebitdaMargin),  "pct"),  arr: CLOUD_DATA.ebitdaMargin, type: "pct",  accent: BRAND.amber  },
  ];
  // Compact KPI summary handed to the chat panel when the user clicks
  // "Analyse more with AI". Plain {label,value} pairs so the agent gets
  // a clean snapshot it can reason over.
  const kpiSnapshot = kpis.map(k => ({ label: k.label, value: k.value }));

  return (
    <div style={{ padding: "22px 24px", display: "flex", flexDirection: "column", gap: 20, overflowY: "auto", height: "100%" }}>
      <div style={{ display: "flex", alignItems: "center", gap: 12 }}>
        <div style={{ width: 36, height: 36, borderRadius: 10, background: BRAND.food + "33", border: `1px solid ${BRAND.food}55`, display: "flex", alignItems: "center", justifyContent: "center", fontSize: 20 }}>☁️</div>
        <div>
          <h1 style={{ fontFamily: BRAND.fontDisplay, fontSize: 20, fontWeight: 800, color: BRAND.heading }}>Intelligent Cloud</h1>
          <p style={{ fontFamily: BRAND.fontMono, fontSize: 11, color: BRAND.t2, letterSpacing: ".08em", fontWeight: 600 }}>INTELLIGENT CLOUD SEGMENT · Q3 2026 RESULTS</p>
        </div>
        <div style={{ marginLeft: "auto", display: "flex", gap: 8 }}>
          {[{ k: "MARGIN", v: last(CLOUD_DATA.ebitdaMargin) >= 0.02, l: "OP INCOME" }, { k: "REV", v: qoq(CLOUD_DATA.revenue) >= 0, l: "QoQ" }, { k: "REVENUE", v: yoy(CLOUD_DATA.gmv) >= 0, l: "YoY" }].map(s => (
            <div key={s.k} style={{ display: "flex", alignItems: "center", gap: 5, padding: "5px 10px", background: BRAND.bg3, border: `1px solid ${BRAND.b0}`, borderRadius: 6 }}>
              <SignalDot status={s.v ? "GREEN" : "YELLOW"} />
              <span style={{ fontFamily: BRAND.fontMono, fontSize: 9, color: BRAND.t1 }}>{s.k} · {s.l}</span>
            </div>
          ))}
        </div>
      </div>

      <div style={{ display: "grid", gridTemplateColumns: "repeat(4, 1fr)", gap: 10 }}>
        {kpis.map(k => <KpiCard key={k.label} {...k} />)}
      </div>

      <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 10 }}>
        <ChartCard title="Revenue Trend ($B)" accent={BRAND.food}>
          <ResponsiveContainer width="100%" height={130}>
            <AreaChart data={toChart(CLOUD_DATA.gmv)}>
              <defs>
                <linearGradient id="foodGmv" x1="0" y1="0" x2="0" y2="1">
                  <stop offset="5%" stopColor={BRAND.food} stopOpacity={0.25} />
                  <stop offset="95%" stopColor={BRAND.food} stopOpacity={0} />
                </linearGradient>
              </defs>
              <XAxis dataKey="m" tick={TICK} axisLine={false} tickLine={false} />
              <YAxis tick={TICK} axisLine={false} tickLine={false} domain={["auto", "auto"]} />
              <Tooltip content={<CT />} />
              <Area type="monotone" dataKey="v" name="Revenue $B" stroke={BRAND.food} strokeWidth={2} fill="url(#foodGmv)" dot={false} />
            </AreaChart>
          </ResponsiveContainer>
        </ChartCard>

        <ChartCard title="Op Margin (%)" accent={BRAND.food}>
          <ResponsiveContainer width="100%" height={130}>
            <LineChart data={toChart(CLOUD_DATA.ebitdaMargin)}>
              <XAxis dataKey="m" tick={TICK} axisLine={false} tickLine={false} />
              <YAxis tick={TICK} axisLine={false} tickLine={false} tickFormatter={(v) => `${(v * 100).toFixed(1)}%`} domain={["auto", "auto"]} />
              <Tooltip content={<CT />} />
              <Line type="monotone" dataKey="v" name="Op Margin" stroke={BRAND.green} strokeWidth={2} dot={false} />
            </LineChart>
          </ResponsiveContainer>
        </ChartCard>
      </div>

      <ChartCard title="Intelligent Cloud Q3 2026 Snapshot ($B)">
        <ResponsiveContainer width="100%" height={140}>
          <BarChart data={CLOUD_DATA.q4Snapshot} layout="vertical">
            <XAxis type="number" tick={TICK} axisLine={false} tickLine={false} />
            <YAxis dataKey="name" type="category" tick={TICK} axisLine={false} tickLine={false} width={90} />
            <Tooltip content={<CT />} />
            <Bar dataKey="value" name="Value $M" radius={[0, 4, 4, 0]}>
              {CLOUD_DATA.q4Snapshot.map((p) => <Cell key={p.name} fill={p.color} />)}
            </Bar>
          </BarChart>
        </ResponsiveContainer>
      </ChartCard>

      <AIExplanationCard
        name="intelligent_cloud"
        displayName="Intelligent Cloud"
        accent={BRAND.food}
        kpis={kpiSnapshot}
        onSendToChat={onSendToChat}
      />
    </div>
  );
}

/* ─── Productivity Tab ──────────────────────────────────────────────────── */
function ProductivityTab({ onSendToChat } = {}) {
  const kpis = [
    { label: "REVENUE",              value: fmt(last(PRODUCTIVITY_DATA.gmv),             "usdm"),arr: PRODUCTIVITY_DATA.gmv,            type: "usd", accent: BRAND.car   },
    { label: "Office 365 Rev",          value: fmt(last(PRODUCTIVITY_DATA.revenue),         "usdm"),arr: PRODUCTIVITY_DATA.revenue,        type: "usd", accent: BRAND.t1    },
    { label: "OP INCOME",           value: fmt(last(PRODUCTIVITY_DATA.ebitda),          "usdm"),arr: PRODUCTIVITY_DATA.ebitda,         type: "usd", accent: BRAND.green },
    { label: "Op Margin",    value: fmt(last(PRODUCTIVITY_DATA.ebitdaMargin),    "pct"), arr: PRODUCTIVITY_DATA.ebitdaMargin,   type: "pct", accent: BRAND.amber },
  ];
  const kpiSnapshot = kpis.map(k => ({ label: k.label, value: k.value }));

  return (
    <div style={{ padding: "22px 24px", display: "flex", flexDirection: "column", gap: 20, overflowY: "auto", height: "100%" }}>
      <div style={{ display: "flex", alignItems: "center", gap: 12 }}>
        <div style={{ width: 36, height: 36, borderRadius: 10, background: BRAND.car + "33", border: `1px solid ${BRAND.car}55`, display: "flex", alignItems: "center", justifyContent: "center", fontSize: 20 }}>💼</div>
        <div>
          <h1 style={{ fontFamily: BRAND.fontDisplay, fontSize: 20, fontWeight: 800, color: BRAND.heading }}>Productivity</h1>
          <p style={{ fontFamily: BRAND.fontMono, fontSize: 11, color: BRAND.t2, letterSpacing: ".08em", fontWeight: 600 }}>PRODUCTIVITY SEGMENT · Q3 2026 RESULTS</p>
        </div>
        <div style={{ marginLeft: "auto", display: "flex", gap: 8 }}>
          {[{ k: "REVENUE", v: yoy(PRODUCTIVITY_DATA.gmv) >= 0, l: "YoY" }, { k: "REV", v: qoq(PRODUCTIVITY_DATA.revenue) >= 0, l: "QoQ" }, { k: "OP INCOME", v: qoq(PRODUCTIVITY_DATA.ebitda) >= 0, l: "QoQ" }].map(s => (
            <div key={s.k} style={{ display: "flex", alignItems: "center", gap: 5, padding: "5px 10px", background: BRAND.bg3, border: `1px solid ${BRAND.b0}`, borderRadius: 6 }}>
              <SignalDot status={s.v ? "GREEN" : "YELLOW"} />
              <span style={{ fontFamily: BRAND.fontMono, fontSize: 9, color: BRAND.t1 }}>{s.k} · {s.l}</span>
            </div>
          ))}
        </div>
      </div>

      <div style={{ display: "grid", gridTemplateColumns: "repeat(4, 1fr)", gap: 10 }}>
        {kpis.map(k => <KpiCard key={k.label} {...k} />)}
      </div>

      <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 10 }}>
        <ChartCard title="Productivity Revenue Trend ($B)" accent={BRAND.car}>
          <ResponsiveContainer width="100%" height={130}>
            <AreaChart data={toChart(PRODUCTIVITY_DATA.gmv)}>
              <defs>
                <linearGradient id="carTrips" x1="0" y1="0" x2="0" y2="1">
                  <stop offset="5%" stopColor={BRAND.car} stopOpacity={0.25} />
                  <stop offset="95%" stopColor={BRAND.car} stopOpacity={0} />
                </linearGradient>
              </defs>
              <XAxis dataKey="m" tick={TICK} axisLine={false} tickLine={false} />
              <YAxis tick={TICK} axisLine={false} tickLine={false} domain={["auto", "auto"]} />
              <Tooltip content={<CT />} />
              <Area type="monotone" dataKey="v" name="Revenue $B" stroke={BRAND.car} strokeWidth={2} fill="url(#carTrips)" dot={false} />
            </AreaChart>
          </ResponsiveContainer>
        </ChartCard>

        <ChartCard title="Revenue vs Op Income" accent={BRAND.car}>
          <ResponsiveContainer width="100%" height={130}>
            <LineChart data={QUARTERS.map((m, i) => ({ m, revenue: PRODUCTIVITY_DATA.revenue.values[i], ebitda: PRODUCTIVITY_DATA.ebitda.values[i] }))}>
              <XAxis dataKey="m" tick={TICK} axisLine={false} tickLine={false} />
              <YAxis tick={TICK} axisLine={false} tickLine={false} />
              <Tooltip content={<CT />} />
              <Legend wrapperStyle={{ fontFamily: BRAND.fontMono, fontSize: 9, color: BRAND.t2 }} />
              <Line type="monotone" dataKey="revenue" name="Revenue $B" stroke={BRAND.car} strokeWidth={2} dot={false} />
              <Line type="monotone" dataKey="ebitda" name="OP INCOME $B" stroke={BRAND.amber} strokeWidth={2} dot={false} strokeDasharray="4 2" />
            </LineChart>
          </ResponsiveContainer>
        </ChartCard>
      </div>

      <ChartCard title="Productivity Q3 2026 Snapshot ($B)">
        <ResponsiveContainer width="100%" height={140}>
          <BarChart data={PRODUCTIVITY_DATA.q4Snapshot} layout="vertical">
            <XAxis type="number" tick={TICK} axisLine={false} tickLine={false} />
            <YAxis dataKey="name" type="category" tick={TICK} axisLine={false} tickLine={false} width={90} />
            <Tooltip content={<CT />} />
            <Bar dataKey="value" name="Value $M" radius={[0, 4, 4, 0]}>
              {PRODUCTIVITY_DATA.q4Snapshot.map((p) => <Cell key={p.name} fill={p.color} />)}
            </Bar>
          </BarChart>
        </ResponsiveContainer>
      </ChartCard>

      <AIExplanationCard
        name="productivity"
        displayName="Productivity & Business Processes"
        accent={BRAND.car}
        kpis={kpiSnapshot}
        onSendToChat={onSendToChat}
      />
    </div>
  );
}

/* ─── Personal Computing Tab ────────────────────────────────────────── */
function FinancialServicesTab({ onSendToChat } = {}) {
  const kpis = [
    { label: "Personal Computing Revenue", value: fmt(last(COMPUTING_DATA.revenue), "usdm"), arr: COMPUTING_DATA.revenue, type: "usd", accent: BRAND.pay   },
    { label: "OP INCOME",                value: fmt(last(COMPUTING_DATA.ebitda),      "usdm"), arr: COMPUTING_DATA.ebitda,      type: "usd", accent: BRAND.green },
    { label: "Backlog",             value: fmt(last(COMPUTING_DATA.loanBook),    "usdm"), arr: COMPUTING_DATA.loanBook,    type: "usd", accent: BRAND.pay    },
    { label: "Op Margin",         value: fmt(last(COMPUTING_DATA.ebitdaMargin), "pct"), arr: COMPUTING_DATA.ebitdaMargin, type: "pct", accent: BRAND.amber },
  ];
  const kpiSnapshot = kpis.map(k => ({ label: k.label, value: k.value }));

  return (
    <div style={{ padding: "22px 24px", display: "flex", flexDirection: "column", gap: 20, overflowY: "auto", height: "100%" }}>
      <div style={{ display: "flex", alignItems: "center", gap: 12 }}>
        <div style={{ width: 36, height: 36, borderRadius: 10, background: BRAND.pay + "33", border: `1px solid ${BRAND.pay}55`, display: "flex", alignItems: "center", justifyContent: "center", fontSize: 20 }}>💻</div>
        <div>
          <h1 style={{ fontFamily: BRAND.fontDisplay, fontSize: 20, fontWeight: 800, color: BRAND.heading }}>Personal Computing</h1>
          <p style={{ fontFamily: BRAND.fontMono, fontSize: 11, color: BRAND.t2, letterSpacing: ".08em", fontWeight: 600 }}>PERSONAL COMPUTING SEGMENT · Q3 2026 RESULTS</p>
        </div>
        <div style={{ marginLeft: "auto", display: "flex", gap: 8 }}>
          {[{ k: "REV", v: yoy(COMPUTING_DATA.revenue) >= 0, l: "YoY" }, { k: "BACKLOG", v: qoq(COMPUTING_DATA.loanBook) >= 0, l: "Scaling" }, { k: "OP INCOME", v: qoq(COMPUTING_DATA.ebitda) >= 0, l: "Improving" }].map(s => (
            <div key={s.k} style={{ display: "flex", alignItems: "center", gap: 5, padding: "5px 10px", background: BRAND.bg3, border: `1px solid ${BRAND.b0}`, borderRadius: 6 }}>
              <SignalDot status={s.v ? "GREEN" : "YELLOW"} />
              <span style={{ fontFamily: BRAND.fontMono, fontSize: 9, color: BRAND.t1 }}>{s.k} · {s.l}</span>
            </div>
          ))}
        </div>
      </div>

      <div style={{ display: "grid", gridTemplateColumns: "repeat(4, 1fr)", gap: 10 }}>
        {kpis.map(k => <KpiCard key={k.label} {...k} />)}
      </div>

      <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 10 }}>
        <ChartCard title="Personal Computing Revenue ($M)" accent={BRAND.pay}>
          <ResponsiveContainer width="100%" height={130}>
            <AreaChart data={toChart(COMPUTING_DATA.revenue)}>
              <defs>
                <linearGradient id="payTpv" x1="0" y1="0" x2="0" y2="1">
                  <stop offset="5%" stopColor={BRAND.pay} stopOpacity={0.25} />
                  <stop offset="95%" stopColor={BRAND.pay} stopOpacity={0} />
                </linearGradient>
              </defs>
              <XAxis dataKey="m" tick={TICK} axisLine={false} tickLine={false} />
              <YAxis tick={TICK} axisLine={false} tickLine={false} domain={["auto", "auto"]} />
              <Tooltip content={<CT />} />
              <Area type="monotone" dataKey="v" name="Revenue $B" stroke={BRAND.pay} strokeWidth={2} fill="url(#payTpv)" dot={false} />
            </AreaChart>
          </ResponsiveContainer>
        </ChartCard>

        <ChartCard title="Backlog vs OP INCOME" accent={BRAND.pay}>
          <ResponsiveContainer width="100%" height={130}>
            <LineChart data={QUARTERS.map((m, i) => ({ m, loanBook: COMPUTING_DATA.loanBook.values[i], ebitda: COMPUTING_DATA.ebitda.values[i] }))}>
              <XAxis dataKey="m" tick={TICK} axisLine={false} tickLine={false} />
              <YAxis tick={TICK} axisLine={false} tickLine={false} />
              <Tooltip content={<CT />} />
              <Legend wrapperStyle={{ fontFamily: BRAND.fontMono, fontSize: 9, color: BRAND.t2 }} />
              <Line type="monotone" dataKey="loanBook" name="Backlog $M" stroke={BRAND.pay} strokeWidth={2} dot={false} />
              <Line type="monotone" dataKey="ebitda" name="OP INCOME $B" stroke={BRAND.red} strokeWidth={2} dot={false} strokeDasharray="4 2" />
            </LineChart>
          </ResponsiveContainer>
        </ChartCard>
      </div>

      <ChartCard title="Personal Computing Snapshot ($M — Q3 2026)">
        <ResponsiveContainer width="100%" height={130}>
          <BarChart data={COMPUTING_DATA.q4Snapshot} layout="vertical">
            <XAxis type="number" tick={TICK} axisLine={false} tickLine={false} />
            <YAxis dataKey="name" type="category" tick={{ ...TICK, fontSize: 8 }} axisLine={false} tickLine={false} width={90} />
            <Tooltip content={<CT />} />
            <Bar dataKey="value" name="Value $M" radius={[0, 4, 4, 0]}>
              {COMPUTING_DATA.q4Snapshot.map((p) => <Cell key={p.name} fill={p.color} />)}
            </Bar>
          </BarChart>
        </ResponsiveContainer>
      </ChartCard>

      <AIExplanationCard
        name="personal_computing"
        displayName="More Personal Computing"
        accent={BRAND.pay}
        kpis={kpiSnapshot}
        onSendToChat={onSendToChat}
      />
    </div>
  );
}


/* ─── Tab Bar ───────────────────────────────────────────────────────── */
function TabBar({ active, setActive }) {
  const [showDropdown, setShowDropdown] = useState(false);
  const tabs = [
    { id: "Microsoft Overall Financials",  label: "Microsoft Overall Financials",  icon: "globe", color: BRAND.primary },
    { id: "Intelligent Cloud", label: "Intelligent Cloud", icon: "trendingUp", color: BRAND.food },
    { id: "Productivity",  label: "Productivity",  icon: "briefcase", color: BRAND.car  },
    { id: "Personal Computing",  label: "Personal Computing",  icon: "gear", color: BRAND.pay  },
  ];
  
  const subServices = ["Azure", "Office", "Xbox"];

  return (
    <div style={{ display: "flex", gap: 4, padding: "0 24px", borderBottom: `1px solid ${BRAND.b0}`, background: BRAND.bg1, flexShrink: 0, position: "relative" }}>
      {tabs.map(t => {
        const isActive = active === t.id;
        return (
          <button
            key={t.id}
            onClick={() => { setActive(t.id); setShowDropdown(false); }}
            style={{
              background: "transparent", border: "none", cursor: "pointer",
              padding: "12px 18px", display: "flex", alignItems: "center", gap: 7,
              fontFamily: BRAND.fontMono, fontSize: 11, fontWeight: isActive ? 700 : 400,
              color: isActive ? t.color : BRAND.t2,
              borderBottom: `2px solid ${isActive ? t.color : "transparent"}`,
              marginBottom: -1, transition: "all .15s",
            }}
          >
            <span style={{ display: "inline-flex", alignItems: "center" }}>{t.icon && ICON_MAP[t.icon]?.(16)}</span>
            <span>{t.label}</span>
          </button>
        );
      })}
      
      {/* Dropdown Button */}
      <div style={{ position: "relative" }}>
          <button
            onClick={() => setShowDropdown(!showDropdown)}
            style={{
              background: "transparent", border: "none", cursor: "pointer",
              padding: "12px 18px", display: "flex", alignItems: "center", gap: 7,
              fontFamily: BRAND.fontMono, fontSize: 11, fontWeight: subServices.includes(active) ? 700 : 400,
              color: subServices.includes(active) ? BRAND.primary : BRAND.t2,
              borderBottom: `2px solid ${subServices.includes(active) ? BRAND.primary : "transparent"}`,
              marginBottom: -1, transition: "all .15s",
            }}
          >
            <span style={{ display: "inline-flex", alignItems: "center" }}>{ICON_MAP["list"]?.(16)}</span>
            <span>See other metrices ▾</span>
          </button>
          
          {showDropdown && (
              <div style={{
                  position: "absolute", top: "100%", left: 0, background: BRAND.bg0, 
                  border: `1px solid ${BRAND.b0}`, borderRadius: 8, padding: 8, 
                  display: "flex", flexDirection: "column", gap: 4, zIndex: 100, minWidth: 160,
                  boxShadow: "0 4px 12px rgba(0,0,0,0.2)"
              }}>
                  {subServices.map(s => (
                      <button 
                          key={s}
                          onClick={() => { setActive(s); setShowDropdown(false); }}
                          style={{
                              background: "transparent", border: "none", cursor: "pointer",
                              padding: "8px 12px", textAlign: "left", borderRadius: 4,
                              fontFamily: BRAND.fontMono, fontSize: 11, color: active === s ? BRAND.primary : BRAND.t0,
                          }}
                          onMouseOver={(e) => e.currentTarget.style.background = BRAND.bg2}
                          onMouseOut={(e) => e.currentTarget.style.background = "transparent"}
                      >
                          {s}
                      </button>
                  ))}
              </div>
          )}
      </div>
    </div>
  );
}


/* ─── Root Component ────────────────────────────────────────────────── */
export default function MicrosoftCommandCenter({ onSendToChat } = {}) {
  const [activeTab, setActiveTab] = useState("Microsoft Overall Financials");
  const [clock, setClock] = useState("");

  useEffect(() => {
    const tick = () => {
      const n = new Date();
      setClock(n.toLocaleString("en-US", { timeZone: "America/Los_Angeles", day: "2-digit", month: "short", year: "numeric", hour: "2-digit", minute: "2-digit" }).toUpperCase() + " PT");
    };
    tick();
    const id = setInterval(tick, 1000);
    return () => clearInterval(id);
  }, []);

  return (
    <div style={{ background: BRAND.bg0, color: BRAND.t0, fontFamily: BRAND.fontUi, height: "100vh", display: "flex", flexDirection: "column", overflow: "hidden" }}>
      {/* Fonts (Inter) are declared in CommandLayout's
          GLOBAL_CSS — no @import needed here. */}

      {/* Top Nav */}
      <nav style={{
        background: BRAND.bg1, borderBottom: `1px solid ${BRAND.b0}`,
        padding: "0 24px", height: 56, display: "flex", alignItems: "center",
        justifyContent: "space-between", flexShrink: 0
      }}>
        <div style={{ display: "flex", alignItems: "center", gap: 12 }}>
          {/* Microsoft Logo */}
          <div style={{ display: "flex", alignItems: "center", justifyContent: "center" }}>
            <svg width="28" height="28" viewBox="0 0 24 24" xmlns="http://www.w3.org/2000/svg">
              <rect x="2" y="2" width="9" height="9" fill="#f25022"/>
              <rect x="13" y="2" width="9" height="9" fill="#7fba00"/>
              <rect x="2" y="13" width="9" height="9" fill="#00a4ef"/>
              <rect x="13" y="13" width="9" height="9" fill="#ffb900"/>
            </svg>
          </div>
          <div>
            <div style={{ fontFamily: BRAND.fontDisplay, fontSize: 14, fontWeight: 700, color: BRAND.heading, letterSpacing: "-.01em" }}>
              Microsoft <span style={{ color: BRAND.primary }}>Command Center</span>
            </div>
            <div style={{ fontFamily: BRAND.fontMono, fontSize: 8, color: BRAND.t3, letterSpacing: ".15em", textTransform: "uppercase" }}>FINANCIAL INTELLIGENCE · EMPOWERING EVERY PERSON AND ORGANIZATION</div>
          </div>
        </div>

        <div style={{ display: "flex", alignItems: "center", gap: 16 }}>
          <div style={{ display: "flex", alignItems: "center", gap: 6, padding: "5px 12px", background: BRAND.primary + "18", border: `1px solid ${BRAND.primary}33`, borderRadius: 20 }}>
            <div style={{ width: 6, height: 6, borderRadius: "50%", background: BRAND.primary, animation: "pulse 2s infinite" }} />
            <span style={{ fontFamily: BRAND.fontMono, fontSize: 9, color: BRAND.primary, letterSpacing: ".06em" }}>LIVE</span>
          </div>
          <span style={{ fontFamily: BRAND.fontMono, fontSize: 9, color: BRAND.t2 }}>{clock}</span>
          <div style={{ width: 32, height: 32, borderRadius: "50%", background: BRAND.bg3, border: `1px solid ${BRAND.b1}`, display: "flex", alignItems: "center", justifyContent: "center", fontFamily: BRAND.fontMono, fontSize: 9, color: BRAND.primary, fontWeight: 700 }}>CEO</div>
        </div>
      </nav>

      {/* Tab Bar */}
      <TabBar active={activeTab} setActive={setActiveTab} />

      {/* Content */}
      <div style={{ flex: 1, overflow: "hidden" }}>
                {activeTab === "Microsoft Overall Financials"  && <OverallTab setActiveTab={setActiveTab} />}
        {activeTab === "Intelligent Cloud" && <CloudTab onSendToChat={onSendToChat} />}
        {activeTab === "Productivity"  && <ProductivityTab onSendToChat={onSendToChat} />}
        {activeTab === "Personal Computing"  && <FinancialServicesTab onSendToChat={onSendToChat} />}
        {["Azure", "Office", "Xbox"].includes(activeTab) && <SubServiceTab service={activeTab} />}
      </div>

      <style>{`@keyframes pulse { 0%,100%{opacity:.5}50%{opacity:1} }`}</style>
    </div>
  );
}
