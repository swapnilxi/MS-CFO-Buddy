import { useEffect, useState } from "react";
import AgentCard from "./AgentCard";
import Markdown from "../../pages/microsoft/components/Markdown";
import { ICON_MAP, IconThumbUp, IconThumbDown } from "../icons";

/**
 * Renders a single agent's reply: a coloured header, structured cards
 * (from the tools the agent ran), the narrative text, a "Sources"
 * accordion listing the KB documents that grounded the answer, and a
 * footer chip-row of every tool the agent invoked this turn.
 */

const API = import.meta.env.VITE_API_URL || "http://127.0.0.1:8000";

// Friendly labels for the tools the AI Finance Agent exposes. Anything
// not in this map renders with its raw key (snake_case). Adding a new
// tool here is the only place the chat UI needs to know about it.
const TOOL_LABELS = {
  search_knowledge_base: "Knowledge Base",
  cash_pulse:            "Cash Pulse",
  cash_forecast:         "Cash Forecast",
  scenario_model:        "Scenario Model",
  compute_tripwires:     "Tripwires",
  risk_scan:             "Risk Scan",
  allocate_budget:       "Capital Allocation",
  stress_test:           "Stress Test",
  unit_economics:        "Unit Economics",
  discount_impact:       "Discount Impact",
  ops_signals:           "Ops Signals",
  qoq_growth:            "QoQ Growth %",
  neon_list_tools:       "Neon · list tools",
  neon_describe_schema:  "Neon · describe schema",
  neon_run_sql:          "Neon · run SQL",
};

// One-line rationale per tool — surfaced in the Thinking panel so the
// reader knows *why* the supervisor decided to fire each tool, not just
// that it ran. Keep these short; the panel is meant to read like a
// margin note, not a treatise.
const TOOL_RATIONALE = {
  search_knowledge_base: "Pulled Microsoft earnings / CFO commentary as ground truth.",
  cash_pulse:            "Snapped current cash, burn, and runway.",
  cash_forecast:         "Projected 30/60/90-day cash under three burn shocks.",
  scenario_model:        "Modelled Conservative / Base / Aggressive trajectories.",
  compute_tripwires:     "Checked cash guardrails for any breaches.",
  risk_scan:             "Scored runway, burn intensity, unit-econ and concentration risks.",
  allocate_budget:       "Proposed a fresh split vs benchmark across categories.",
  stress_test:           "Applied a shock to one metric to size downside.",
  unit_economics:        "Recomputed CM1/CM2 health from live deals.",
  discount_impact:       "Sized the CM2 impact of a pricing what-if.",
  ops_signals:           "Pulled Azure region congestion / service latency signals.",
  qoq_growth:            "Computed quarter-over-quarter % from the numbers supplied.",
};

// Dedupe `sources` by filename — the prefetch usually returns multiple
// chunks from the same document, and we want one row per file.
function dedupeSources(sources) {
  const byFile = new Map();
  for (const s of sources || []) {
    if (!s || !s.source) continue;
    if (!byFile.has(s.source)) {
      byFile.set(s.source, { source: s.source });
    }
  }
  return Array.from(byFile.values());
}

export function SourcesAccordion({ sources }) {
  const [open, setOpen] = useState(false);
  const unique = dedupeSources(sources);
  if (unique.length === 0) return null;

  return (
    <div style={{
      marginTop: 2,
      border: "1px solid var(--b0)",
      borderRadius: 8,
      background: "var(--bg1)",
      overflow: "hidden",
    }}>
      {/* Accordion header — click to expand/collapse */}
      <button
        onClick={() => setOpen(o => !o)}
        style={{
          width: "100%", textAlign: "left", cursor: "pointer",
          background: "transparent", border: "none",
          padding: "7px 10px",
          display: "flex", alignItems: "center", gap: 8,
          color: "var(--t1)", fontFamily: "var(--mono)", fontSize: 10,
          letterSpacing: ".1em", textTransform: "uppercase",
        }}
        aria-expanded={open}
      >
        <span style={{
          display: "inline-block", width: 10, textAlign: "center",
          color: "var(--t2)", fontSize: 9,
          transform: open ? "rotate(90deg)" : "rotate(0)",
          transition: "transform .15s",
        }}>▶</span>
        <span>Sources · {unique.length} document{unique.length === 1 ? "" : "s"}</span>
        <span style={{ flex: 1 }}/>
        <span style={{
          color: "var(--t3)", fontSize: 9, letterSpacing: ".08em",
        }}>{open ? "HIDE" : "SHOW"}</span>
      </button>

      {/* Expanded body — one entry per unique source filename */}
      {open && (
        <div style={{
          padding: "4px 10px 10px 10px",
          display: "flex", flexDirection: "column", gap: 8,
          borderTop: "1px solid var(--b0)",
        }}>
          {unique.map((s, i) => (
            <SourceEntry key={`${s.source}-${i}`} source={s} index={i}/>
          ))}
        </div>
      )}
    </div>
  );
}

function SourceEntry({ source, index }) {
  // Filename only — embedded chunk text and similarity distance are
  // intentionally not surfaced. Citation lists should be a list of
  // documents the answer can be traced to, not a dump of retrieval
  // internals.
  return (
    <div style={{
      display: "flex", alignItems: "center", gap: 8,
      padding: "6px 10px",
      background: "var(--bg2)",
      border: "1px solid var(--b0)",
      borderLeft: "2px solid #0078D4",
      borderRadius: 4,
    }}>
      <span style={{
        fontFamily: "var(--mono)", fontSize: 10, color: "var(--t3)",
        minWidth: 16, textAlign: "right",
      }}>[{index + 1}]</span>
      <div style={{
        fontFamily: "var(--mono)", fontSize: 11, color: "var(--t0)",
        fontWeight: 600, wordBreak: "break-all", letterSpacing: ".02em",
        flex: 1,
      }}>{source.source}</div>
    </div>
  );
}


// ─── Thinking panel ────────────────────────────────────────────────────
// Collapsed-by-default summary of (1) what the supervisor planned for
// this reply and (2) the critique lesson, when one exists for the trace.
// Supervisor data is derived client-side from tools_used. Critique data
// is fetched from /agent-data-log filtered by trace_id; if no critique
// has been generated yet, the critique sub-section quietly hides.
function ThinkingPanel({ traceId, toolsUsed }) {
  const [open, setOpen] = useState(false);
  const [critique, setCritique] = useState(null);

  useEffect(() => {
    if (!traceId) return;
    let cancelled = false;
    fetch(`${API}/agent-data-log?kind=critique&limit=50`)
      .then(r => (r.ok ? r.json() : { items: [] }))
      .then(d => {
        if (cancelled) return;
        const match = (d.items || []).find(it => it.trace_id === traceId);
        if (match) setCritique(match);
      })
      .catch(() => {});
    return () => { cancelled = true; };
  }, [traceId]);

  const ok = (toolsUsed || []).filter(t => t.ok !== false);
  const failed = (toolsUsed || []).filter(t => t.ok === false);
  const planLines = ok.map(t => ({
    tool:   t.tool,
    label:  TOOL_LABELS[t.tool] || t.tool,
    reason: TOOL_RATIONALE[t.tool] || "Invoked by the supervisor for this turn.",
  }));
  const hasSupervisor = planLines.length + failed.length > 0;
  if (!hasSupervisor && !critique) return null;

  return (
    <div style={{
      marginTop: 2,
      border: "1px solid var(--b0)",
      borderRadius: 8,
      background: "var(--bg1)",
      overflow: "hidden",
    }}>
      <button
        onClick={() => setOpen(o => !o)}
        style={{
          width: "100%", textAlign: "left", cursor: "pointer",
          background: "transparent", border: "none",
          padding: "7px 10px",
          display: "flex", alignItems: "center", gap: 8,
          color: "var(--t1)", fontFamily: "var(--mono)", fontSize: 10,
          letterSpacing: ".1em", textTransform: "uppercase",
        }}
        aria-expanded={open}
      >
        <span style={{
          display: "inline-block", width: 10, textAlign: "center",
          color: "var(--t2)", fontSize: 9,
          transform: open ? "rotate(90deg)" : "rotate(0)",
          transition: "transform .15s",
        }}>▶</span>
        <span>
          Thinking · supervisor{critique ? " + critique" : ""}
          {hasSupervisor && ` · ${planLines.length} step${planLines.length === 1 ? "" : "s"}`}
        </span>
        <span style={{ flex: 1 }}/>
        <span style={{
          color: "var(--t3)", fontSize: 9, letterSpacing: ".08em",
        }}>{open ? "HIDE" : "SHOW"}</span>
      </button>

      {open && (
        <div style={{
          padding: "6px 10px 10px 10px",
          display: "flex", flexDirection: "column", gap: 10,
          borderTop: "1px solid var(--b0)",
        }}>
          {hasSupervisor && (
            <div style={{ display: "flex", flexDirection: "column", gap: 6 }}>
              <div style={{
                fontFamily: "var(--mono)", fontSize: 9, color: "var(--t3)",
                letterSpacing: ".1em", textTransform: "uppercase",
              }}>Supervisor plan</div>
              {planLines.map((l, i) => (
                <div key={`${l.tool}-${i}`} style={{
                  display: "grid", gridTemplateColumns: "14px 1fr",
                  columnGap: 8, alignItems: "flex-start",
                  fontSize: 12, lineHeight: 1.55, color: "var(--t1)",
                }}>
                  <span style={{
                    color: "#1a6ee8", fontSize: 10, marginTop: 3,
                  }}>◆</span>
                  <div>
                    <span style={{ fontWeight: 600, color: "var(--t0)" }}>
                      {l.label}
                    </span>
                    <span style={{ color: "var(--t2)" }}> — {l.reason}</span>
                  </div>
                </div>
              ))}
              {failed.length > 0 && (
                <div style={{
                  fontSize: 11, color: "#FF3D5A",
                  fontFamily: "var(--mono)", letterSpacing: ".02em",
                }}>
                  {failed.length} tool{failed.length === 1 ? "" : "s"} failed:{" "}
                  {failed.map(t => t.tool).join(", ")}
                </div>
              )}
            </div>
          )}
          {critique && (
            <div style={{ display: "flex", flexDirection: "column", gap: 6 }}>
              <div style={{
                fontFamily: "var(--mono)", fontSize: 9, color: "var(--t3)",
                letterSpacing: ".1em", textTransform: "uppercase",
              }}>
                Critique · {critique.vote === "up" ? <IconThumbUp size={12}/> : <IconThumbDown size={12}/>}
              </div>
              {critique.lesson && (
                <div style={{ fontSize: 12, lineHeight: 1.55, color: "var(--t0)" }}>
                  <span style={{
                    color: "var(--t3)", fontFamily: "var(--mono)",
                    fontSize: 10, marginRight: 6,
                  }}>LESSON</span>
                  {critique.lesson}
                </div>
              )}
              {critique.what_worked && (
                <div style={{ fontSize: 12, lineHeight: 1.55, color: "var(--t1)" }}>
                  <span style={{
                    color: "var(--t3)", fontFamily: "var(--mono)",
                    fontSize: 10, marginRight: 6,
                  }}>WORKED</span>
                  {critique.what_worked}
                </div>
              )}
              {critique.what_missed && (
                <div style={{ fontSize: 12, lineHeight: 1.55, color: "var(--t1)" }}>
                  <span style={{
                    color: "var(--t3)", fontFamily: "var(--mono)",
                    fontSize: 10, marginRight: 6,
                  }}>MISSED</span>
                  {critique.what_missed}
                </div>
              )}
            </div>
          )}
        </div>
      )}
    </div>
  );
}

function ToolChip({ tool }) {
  const label = TOOL_LABELS[tool.tool] || tool.tool;
  const failed = tool.ok === false;
  const ms = typeof tool.duration_ms === "number" ? `${tool.duration_ms}ms` : null;
  return (
    <span
      title={
        failed
          ? `Failed: ${tool.error || "(unknown error)"}`
          : `Tool: ${tool.tool}${ms ? ` · ${ms}` : ""}`
      }
      style={{
        display: "inline-flex", alignItems: "center", gap: 6,
        padding: "2px 8px", borderRadius: 999,
        border: `1px solid ${failed ? "#FF3D5A55" : "var(--b1)"}`,
        background: failed ? "rgba(255,61,90,.08)" : "var(--bg3)",
        color: failed ? "#FF3D5A" : "var(--t1)",
        fontFamily: "var(--mono)", fontSize: 10,
        letterSpacing: ".02em",
      }}
    >
      <span style={{
        display: "inline-block", width: 5, height: 5, borderRadius: "50%",
        background: failed ? "#FF3D5A" : "#107C10",
      }}/>
      <span>{label}</span>
      {ms && <span style={{ color: "var(--t3)" }}>· {ms}</span>}
    </span>
  );
}

export default function AgentReplyCard({ reply, traceId }) {
  const {
    agent_name, emoji, icon, color, response,
    cards = [], tools_used = [], sources = [],
  } = reply;

  // Hide the chip row when the agent ran no tools, but ALWAYS show it
  // when at least one tool fired — the user explicitly wants to see
  // which "skill" (tool) produced the answer.
  const successfulTools = tools_used.filter(t => t.ok !== false);
  const failedTools     = tools_used.filter(t => t.ok === false);
  const showToolFooter  = tools_used.length > 0;

  return (
    <div style={{
      display: "flex", flexDirection: "column",
      maxWidth: "92%", alignSelf: "flex-start",
      background: "var(--bg2)",
      border: "1px solid var(--b0)",
      borderLeft: `3px solid ${color}`,
      borderRadius: "2px 10px 10px 10px",
      padding: "9px 13px",
      gap: 9,
    }}>
      <div style={{
        display: "flex", alignItems: "center", gap: 6,
        fontFamily: "var(--mono)", fontSize: 9,
        letterSpacing: ".1em", textTransform: "uppercase",
        color,
      }}>
        <span style={{ display: "inline-flex", alignItems: "center" }}>{icon ? ICON_MAP[icon]?.(16) : emoji}</span>
        <span>{agent_name}</span>
      </div>

      {cards.length > 0 && (
        <div style={{ display: "flex", flexDirection: "column", gap: 7 }}>
          {cards.map((c, i) => <AgentCard key={i} card={c}/>)}
        </div>
      )}

      {response && (
        <div style={{
          fontSize: 12.5, lineHeight: 1.7,
          wordBreak: "break-word",
          color: "var(--t0)",
        }}>
          <Markdown text={response}/>
        </div>
      )}

      <ThinkingPanel traceId={traceId} toolsUsed={tools_used}/>

      <SourcesAccordion sources={sources}/>

      {showToolFooter && (
        <div style={{
          marginTop: 2, paddingTop: 8,
          borderTop: "1px dashed var(--b0)",
          display: "flex", flexWrap: "wrap",
          alignItems: "center", gap: 6,
        }}>
          <span style={{
            fontFamily: "var(--mono)", fontSize: 9,
            letterSpacing: ".12em", textTransform: "uppercase",
            color: "var(--t2)", marginRight: 2,
          }}>
            Used to calculate
          </span>
          {successfulTools.map((t, i) => <ToolChip key={`ok-${i}`} tool={t}/>)}
          {failedTools.map((t, i) => <ToolChip key={`err-${i}`} tool={t}/>)}
        </div>
      )}
    </div>
  );
}
