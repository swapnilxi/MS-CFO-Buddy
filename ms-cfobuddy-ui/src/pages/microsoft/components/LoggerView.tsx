// @ts-nocheck
//
// LoggerView — observability tab for chat turns.
//
// Lists recent /chat sessions (newest first) with date-time + question.
// Each row is collapsed by default; expanding fetches the full event
// timeline from /sessions/{id} and renders it as a vertical line/arrow
// diagram showing what agent ran, what tools it called, and how long
// each step took. Refreshes every 6s so a turn finished in the chat
// panel shows up here without a manual reload.

import { useCallback, useEffect, useMemo, useState } from "react";
import { C } from "./theme";

const API = import.meta.env.VITE_API_URL || "http://127.0.0.1:8000";
const REFRESH_MS = 6000;

// ─── Visual vocabulary for event kinds ─────────────────────────────────
// Single-line glyph + color so the diagram reads as a real flow chart,
// not just a JSON dump. Unknown kinds fall through to the neutral case.
const KIND_STYLE: Record<string, { glyph: string; color: string; nameKey: string }> = {
  session_start: { glyph: "◉", color: C.primary,  nameKey: "Session"   },
  session_end:   { glyph: "◉", color: C.primary,  nameKey: "Session"   },
  rag_start:     { glyph: "🔍", color: C.blue, nameKey: "RAG"       },
  rag_end:       { glyph: "🔍", color: C.blue, nameKey: "RAG"       },
  agent_start:   { glyph: "▶",  color: C.primary, nameKey: "Agent"     },
  agent_plan:    { glyph: "≡",  color: C.t1,   nameKey: "Plan"      },
  tool_call:     { glyph: "⚡", color: C.amber, nameKey: "Tool"      },
  llm_start:     { glyph: "✦",  color: C.cyan, nameKey: "LLM"       },
  llm_end:       { glyph: "✦",  color: C.cyan, nameKey: "LLM"       },
  agent_end:     { glyph: "◀",  color: C.primary, nameKey: "Agent"     },
  error:         { glyph: "✖",  color: C.red,  nameKey: "Error"     },
  note:          { glyph: "·",  color: C.t2,   nameKey: "Note"      },
};

function styleFor(kind: string) {
  return KIND_STYLE[kind] || { glyph: "·", color: C.t2, nameKey: kind };
}

function fmtTime(iso?: string) {
  if (!iso) return "—";
  try {
    const d = new Date(iso);
    const pad = (n: number) => String(n).padStart(2, "0");
    return (
      `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())} ` +
      `${pad(d.getHours())}:${pad(d.getMinutes())}:${pad(d.getSeconds())}`
    );
  } catch { return iso; }
}

function fmtMs(ms?: number | null) {
  if (ms == null) return "";
  if (ms < 1000) return `${ms}ms`;
  return `${(ms / 1000).toFixed(2)}s`;
}

function truncate(s: string, n = 110) {
  if (!s) return "";
  return s.length > n ? s.slice(0, n - 1) + "…" : s;
}

// Show a tiny chip per agent that ran in the turn (collapsed row).
function AgentChip({ id }: { id: string }) {
  return (
    <span style={{
      padding: "2px 8px", borderRadius: 999,
      border: `1px solid ${C.b1}`, background: C.bg3,
      fontFamily: C.fontMono, fontSize: 10, color: C.t1,
      letterSpacing: ".04em",
    }}>{id}</span>
  );
}

// One row in the timeline. The left rail is a vertical line + node circle;
// the right side is the label + meta.
function TimelineNode({
  kind, label, detail, duration_ms, ok, indent = 0, last = false,
}: any) {
  const s = styleFor(kind);
  const failed = ok === false;
  const accent = failed ? C.red : s.color;
  return (
    <div style={{
      display: "grid",
      gridTemplateColumns: `${indent * 20}px 22px 1fr`,
      alignItems: "flex-start", columnGap: 10,
    }}>
      {/* Indent column for nesting (tools under agent) */}
      <div/>
      {/* Rail + node */}
      <div style={{ position: "relative", width: 22, alignSelf: "stretch" }}>
        <div style={{
          position: "absolute", left: 10, top: 0, bottom: last ? "50%" : 0,
          width: 1, background: C.b1,
        }}/>
        <div style={{
          position: "absolute", left: 4, top: 4, width: 13, height: 13,
          borderRadius: "50%",
          background: failed ? `${C.red}22` : `${accent}22`,
          border: `1px solid ${accent}`,
          display: "flex", alignItems: "center", justifyContent: "center",
          fontSize: 9, color: accent, lineHeight: 1,
        }}>{s.glyph}</div>
      </div>
      {/* Label + meta */}
      <div style={{ padding: "1px 0 12px 0" }}>
        <div style={{
          display: "flex", alignItems: "center", flexWrap: "wrap",
          gap: 8, lineHeight: 1.3,
        }}>
          <span style={{
            fontFamily: C.fontMono, fontSize: 9, color: accent,
            letterSpacing: ".1em", textTransform: "uppercase",
            padding: "1px 6px", border: `1px solid ${accent}55`,
            borderRadius: 4, background: `${accent}11`,
          }}>{s.nameKey}</span>
          <span style={{
            fontSize: 13, color: failed ? C.red : C.t0, fontWeight: 500,
          }}>{label}</span>
          {duration_ms != null && (
            <span style={{
              fontFamily: C.fontMono, fontSize: 10, color: C.t2,
            }}>{fmtMs(duration_ms)}</span>
          )}
          {failed && (
            <span style={{
              fontFamily: C.fontMono, fontSize: 9, color: C.red,
              letterSpacing: ".1em",
            }}>FAILED</span>
          )}
        </div>
        {detail && Object.keys(detail).length > 0 && (
          <DetailLine detail={detail}/>
        )}
      </div>
    </div>
  );
}

// Compact one-liner of an event's `detail` object — picks the keys most
// useful for a high-level read (tools, hits, sources, output_chars, …)
// and pretty-prints them. Full JSON is hidden behind a tooltip.
function DetailLine({ detail }: { detail: Record<string, any> }) {
  const HEADLINE_KEYS = [
    "tools", "hits", "top_distance", "sources", "agent_id",
    "tools_used", "tools_ok", "tools_failed", "cards", "has_metrics",
    "args", "messages", "output_chars", "top_k", "ok", "error", "reason",
    "question", "request_type",
  ];
  const ordered: [string, any][] = [];
  for (const k of HEADLINE_KEYS) {
    if (detail[k] !== undefined && detail[k] !== null && detail[k] !== "") {
      ordered.push([k, detail[k]]);
    }
  }
  if (ordered.length === 0) return null;
  return (
    <div title={JSON.stringify(detail, null, 2)} style={{
      marginTop: 4, fontFamily: C.fontMono, fontSize: 11, color: C.t2,
      lineHeight: 1.5, wordBreak: "break-word",
    }}>
      {ordered.map(([k, v], i) => (
        <span key={k}>
          {i > 0 && <span style={{ color: C.t3, margin: "0 6px" }}>·</span>}
          <span style={{ color: C.t3 }}>{k}=</span>
          <span style={{ color: C.t1 }}>{truncate(stringify(v), 80)}</span>
        </span>
      ))}
    </div>
  );
}

function stringify(v: any): string {
  if (Array.isArray(v)) return v.map(stringify).join(", ");
  if (typeof v === "object" && v !== null) return JSON.stringify(v);
  return String(v);
}

// Skip the `_start` half of paired events — the matching `_end` already
// carries the duration and any result detail, so showing both would
// double every line and clutter the diagram. Standalone kinds (tool_call,
// agent_plan, error, note) are kept untouched.
function compactTimeline(events: any[]): any[] {
  const PAIRED_STARTS = new Set(["rag_start", "agent_start", "llm_start"]);
  return events.filter(e => !PAIRED_STARTS.has(e.kind));
}

function SessionDetail({ session }: { session: any }) {
  const events = useMemo(() => compactTimeline(session.events || []), [session]);
  return (
    <div style={{
      padding: "12px 14px 14px 14px",
      background: C.bg1, borderTop: `1px solid ${C.b0}`,
    }}>
      <div style={{
        fontFamily: C.fontMono, fontSize: 9, color: C.t3,
        letterSpacing: ".12em", textTransform: "uppercase",
        marginBottom: 8,
      }}>Pipeline trace · {events.length} events</div>
      <div style={{ display: "flex", flexDirection: "column" }}>
        {events.map((e, i) => (
          <TimelineNode
            key={i}
            kind={e.kind}
            label={e.label}
            detail={e.detail}
            duration_ms={e.duration_ms}
            ok={e.ok}
            // Tool calls are nested under the agent that planned them.
            indent={e.parent && e.kind === "tool_call" ? 1 : 0}
            last={i === events.length - 1}
          />
        ))}
        {events.length === 0 && (
          <div style={{
            fontFamily: C.fontMono, fontSize: 11, color: C.t2,
            padding: "10px 0", letterSpacing: ".04em",
          }}>No events recorded for this session.</div>
        )}
      </div>
    </div>
  );
}

function SessionRow({ summary }: { summary: any }) {
  const [open,   setOpen]   = useState(false);
  const [full,   setFull]   = useState<any>(null);
  const [loading, setLoading] = useState(false);
  const [err,    setErr]    = useState<string | null>(null);

  const accent = summary.ok === false ? C.red : C.primary;
  const status = summary.ok === false ? "FAILED" : (summary.ended_at ? "OK" : "RUNNING");

  const expand = useCallback(async () => {
    if (open) { setOpen(false); return; }
    setOpen(true);
    if (full) return;  // already fetched
    setLoading(true);
    setErr(null);
    try {
      const r = await fetch(`${API}/sessions/${summary.id}`);
      if (!r.ok) throw new Error(`HTTP ${r.status}`);
      setFull(await r.json());
    } catch (e: any) {
      setErr(e?.message || "fetch failed");
    } finally {
      setLoading(false);
    }
  }, [open, full, summary.id]);

  return (
    <div style={{
      background: C.bg2, border: `1px solid ${C.b0}`,
      borderRadius: 8, overflow: "hidden",
    }}>
      <button
        onClick={expand}
        style={{
          width: "100%", textAlign: "left", cursor: "pointer",
          padding: "12px 14px", display: "grid",
          gridTemplateColumns: "auto 1fr auto", alignItems: "center",
          columnGap: 14, rowGap: 4,
          background: "transparent", color: C.t0,
          border: "none", borderLeft: `2px solid ${accent}`,
          fontFamily: C.fontUi,
        }}>
        {/* Chevron */}
        <span style={{
          width: 16, color: C.t2, fontSize: 10, fontFamily: C.fontMono,
          transform: open ? "rotate(90deg)" : "rotate(0)",
          transition: "transform .15s",
        }}>▶</span>
        {/* Title row: date-time + question + agent chips */}
        <div style={{ minWidth: 0 }}>
          <div style={{
            display: "flex", alignItems: "baseline", gap: 10, flexWrap: "wrap",
          }}>
            <span style={{
              fontFamily: C.fontMono, fontSize: 10, color: C.t2,
              letterSpacing: ".06em",
            }}>{fmtTime(summary.started_at)}</span>
            <span style={{
              fontSize: 13, color: C.t0, fontWeight: 500,
              overflow: "hidden", textOverflow: "ellipsis",
              whiteSpace: "nowrap", maxWidth: 520,
            }} title={summary.question}>
              {summary.question || "(empty)"}
            </span>
          </div>
          <div style={{
            marginTop: 4, display: "flex", alignItems: "center",
            gap: 6, flexWrap: "wrap",
          }}>
            {(summary.agents || []).map((a: string) => <AgentChip key={a} id={a}/>)}
            {(!summary.agents || summary.agents.length === 0) && (
              <span style={{
                fontFamily: C.fontMono, fontSize: 10, color: C.t3,
                letterSpacing: ".06em",
              }}>no agent (single-prompt path)</span>
            )}
          </div>
        </div>
        {/* Status / duration */}
        <div style={{
          display: "flex", alignItems: "center", gap: 10,
        }}>
          <span style={{
            fontFamily: C.fontMono, fontSize: 10, color: C.t2,
          }}>{summary.event_count} steps</span>
          <span style={{
            fontFamily: C.fontMono, fontSize: 10, color: C.t2,
          }}>{fmtMs(summary.duration_ms)}</span>
          <span style={{
            fontFamily: C.fontMono, fontSize: 9, color: accent,
            letterSpacing: ".1em", padding: "2px 7px",
            border: `1px solid ${accent}55`, borderRadius: 4,
            background: `${accent}11`,
          }}>{status}</span>
        </div>
      </button>

      {open && (
        <>
          {loading && (
            <div style={{
              padding: "12px 14px", fontFamily: C.fontMono, fontSize: 11,
              color: C.t2, borderTop: `1px solid ${C.b0}`,
            }}>Loading…</div>
          )}
          {err && (
            <div style={{
              padding: "12px 14px", fontFamily: C.fontMono, fontSize: 11,
              color: C.red, borderTop: `1px solid ${C.b0}`,
            }}>{err}</div>
          )}
          {full && <SessionDetail session={full}/>}
        </>
      )}
    </div>
  );
}

// ─── Agent-data-log summary row ────────────────────────────────────────
// Renders one supervisor-plan / workflow-plan / critique entry from
// /agent-data-log. We keep these visually distinct from the session rows
// — they're a flat append-only list, not a tree of events.
function AgentDataLogRow({ entry }: { entry: any }) {
  const kind = entry.kind || "entry";
  let title = "";
  let accent = C.t1;
  let chips: { label: string; value: string }[] = [];

  if (kind === "plan") {
    title = `${entry.agent_name || entry.agent_id || "agent"} · supervisor plan`;
    accent = C.cyan || C.t1;
    chips = [
      { label: "tools", value: (entry.tools_planned || []).join(", ") || "—" },
      { label: "ok",    value: `${entry.tools_ok ?? 0}` },
      { label: "fail",  value: `${entry.tools_failed ?? 0}` },
      { label: "src",   value: `${entry.sources_count ?? 0}` },
    ];
  } else if (kind === "workflow_plan") {
    title = `${entry.workflow_name || entry.workflow_id} · workflow ${entry.phase}`;
    accent = C.primary;
    chips = [
      { label: "agents", value: (entry.agents || []).join(" → ") || "—" },
    ];
  } else if (kind === "critique") {
    title = `${entry.vote === "up" ? "👍" : "👎"} critique · ${entry.agent_id || "—"}`;
    accent = entry.vote === "up" ? (C.green || C.t1) : (C.amber || C.red);
    chips = [
      { label: "lesson",  value: entry.lesson  || "" },
      { label: "missed",  value: entry.what_missed || "" },
      { label: "worked",  value: entry.what_worked || "" },
    ];
  } else {
    title = kind;
  }

  return (
    <div style={{
      background: C.bg2, border: `1px solid ${C.b0}`,
      borderLeft: `2px solid ${accent}`,
      borderRadius: 8, padding: "10px 14px",
      display: "grid", gridTemplateColumns: "auto 1fr", columnGap: 12,
      alignItems: "flex-start",
    }}>
      <div style={{
        fontFamily: C.fontMono, fontSize: 9, color: C.t2,
        letterSpacing: ".06em", paddingTop: 2, whiteSpace: "nowrap",
      }}>{fmtTime(entry.timestamp)}</div>
      <div style={{ minWidth: 0 }}>
        <div style={{
          display: "flex", alignItems: "center", gap: 8, flexWrap: "wrap",
        }}>
          <span style={{
            fontFamily: C.fontMono, fontSize: 9, color: accent,
            letterSpacing: ".1em", textTransform: "uppercase",
            padding: "1px 6px", border: `1px solid ${accent}55`,
            borderRadius: 4, background: `${accent}11`,
          }}>{kind}</span>
          <span style={{ fontSize: 13, color: C.t0, fontWeight: 500 }}>
            {title}
          </span>
          {entry.trace_id && (
            <span style={{
              fontFamily: C.fontMono, fontSize: 9, color: C.t3,
            }}>trace={entry.trace_id.slice(0, 8)}</span>
          )}
        </div>
        {entry.message && (
          <div style={{
            marginTop: 4, fontSize: 12, color: C.t1,
            overflow: "hidden", textOverflow: "ellipsis",
            whiteSpace: "nowrap",
          }} title={entry.message}>{truncate(entry.message, 200)}</div>
        )}
        <div style={{
          marginTop: 6, fontFamily: C.fontMono, fontSize: 11, color: C.t2,
          display: "flex", flexWrap: "wrap", rowGap: 4,
        }}>
          {chips.filter(c => c.value).map((c, i) => (
            <span key={c.label}>
              {i > 0 && <span style={{ color: C.t3, margin: "0 6px" }}>·</span>}
              <span style={{ color: C.t3 }}>{c.label}=</span>
              <span style={{ color: C.t1 }}>{truncate(c.value, 140)}</span>
            </span>
          ))}
        </div>
      </div>
    </div>
  );
}

const ADL_KINDS: { key: string; label: string }[] = [
  { key: "",              label: "ALL"       },
  { key: "plan",          label: "PLAN"      },
  { key: "workflow_plan", label: "WORKFLOW"  },
  { key: "critique",      label: "CRITIQUE"  },
];

export default function LoggerView() {
  const [sessions, setSessions] = useState<any[]>([]);
  const [loading,  setLoading]  = useState(true);
  const [error,    setError]    = useState<string | null>(null);

  // agent-data-log state — flat append-only feed, refreshes alongside
  // the session list.
  const [adlEntries, setAdlEntries] = useState<any[]>([]);
  const [adlError,   setAdlError]   = useState<string | null>(null);
  const [adlKind,    setAdlKind]    = useState<string>("");

  const reload = useCallback(async () => {
    try {
      const r = await fetch(`${API}/sessions`);
      if (!r.ok) throw new Error(`HTTP ${r.status}`);
      const d = await r.json();
      setSessions(d.sessions || []);
      setError(null);
    } catch (e: any) {
      setError(e?.message || "fetch failed");
    } finally {
      setLoading(false);
    }

    // /agent-data-log is best-effort — it loads in parallel and a
    // failure here must not blank out the session list above.
    try {
      const q = adlKind ? `?kind=${encodeURIComponent(adlKind)}&limit=200` : "?limit=200";
      const r = await fetch(`${API}/agent-data-log${q}`);
      if (!r.ok) throw new Error(`HTTP ${r.status}`);
      const d = await r.json();
      setAdlEntries(d.items || []);
      setAdlError(null);
    } catch (e: any) {
      setAdlError(e?.message || "fetch failed");
    }
  }, [adlKind]);

  useEffect(() => {
    reload();
    const id = setInterval(reload, REFRESH_MS);
    return () => clearInterval(id);
  }, [reload]);

  const clearAll = useCallback(async () => {
    if (!confirm("Clear all session traces?")) return;
    await fetch(`${API}/sessions`, { method: "DELETE" });
    reload();
  }, [reload]);

  return (
    <div style={{
      padding: "22px 24px",
      display: "flex", flexDirection: "column", gap: 16,
      overflowY: "auto", height: "100%",
      color: C.t0, fontFamily: C.fontUi,
    }}>
      {/* Header */}
      <div style={{ display: "flex", alignItems: "flex-start", gap: 12 }}>
        <div style={{
          width: 38, height: 38, borderRadius: 10,
          background: `${C.primary}22`, border: `1px solid ${C.primary}55`,
          display: "flex", alignItems: "center", justifyContent: "center",
          color: C.primary, flexShrink: 0, fontSize: 18,
        }}>📜</div>
        <div style={{ flex: 1 }}>
          <h1 style={{
            fontSize: 20, fontWeight: 800, color: C.heading,
            letterSpacing: "-.02em", lineHeight: 1.1,
          }}>Logger</h1>
          <p style={{
            fontFamily: C.fontMono, fontSize: 9, color: C.t2,
            letterSpacing: ".12em", marginTop: 4, textTransform: "uppercase",
          }}>SESSION TRACE · AGENT · SKILL · RAG · LLM</p>
        </div>
        <button onClick={reload} style={{
          padding: "6px 12px", borderRadius: 6,
          border: `1px solid ${C.b1}`, background: C.bg2,
          fontFamily: C.fontMono, fontSize: 10, letterSpacing: ".08em",
          color: C.t1, cursor: "pointer",
        }}>REFRESH</button>
        <button onClick={clearAll} style={{
          padding: "6px 12px", borderRadius: 6,
          border: `1px solid ${C.red}55`, background: `${C.red}11`,
          fontFamily: C.fontMono, fontSize: 10, letterSpacing: ".08em",
          color: C.red, cursor: "pointer",
        }}>CLEAR</button>
      </div>

      {/* Legend */}
      <div style={{
        background: C.bg2, border: `1px solid ${C.b0}`,
        borderTop: `2px solid ${C.primary}`, borderRadius: 10,
        padding: "10px 14px", display: "flex", alignItems: "center",
        gap: 16, flexWrap: "wrap",
      }}>
        <span style={{
          fontFamily: C.fontMono, fontSize: 9, color: C.t2,
          letterSpacing: ".12em", textTransform: "uppercase",
        }}>Legend</span>
        {["rag_end", "agent_start", "agent_plan", "tool_call", "llm_end", "error"].map(k => {
          const s = styleFor(k);
          return (
            <span key={k} style={{
              display: "inline-flex", alignItems: "center", gap: 6,
              fontFamily: C.fontMono, fontSize: 10, color: C.t1,
            }}>
              <span style={{
                width: 14, height: 14, borderRadius: "50%",
                border: `1px solid ${s.color}`, background: `${s.color}22`,
                display: "inline-flex", alignItems: "center", justifyContent: "center",
                fontSize: 8, color: s.color,
              }}>{s.glyph}</span>
              {s.nameKey}
            </span>
          );
        })}
      </div>

      {/* Agent-data-log: supervisor planning + critique summaries */}
      <div style={{
        background: C.bg2, border: `1px solid ${C.b0}`,
        borderTop: `2px solid ${C.cyan || C.primary}`,
        borderRadius: 10, padding: "12px 14px",
        display: "flex", flexDirection: "column", gap: 10,
      }}>
        <div style={{
          display: "flex", alignItems: "center", gap: 12, flexWrap: "wrap",
        }}>
          <span style={{
            fontFamily: C.fontMono, fontSize: 10, color: C.t1,
            letterSpacing: ".12em", textTransform: "uppercase",
          }}>Agent-data-log</span>
          <span style={{
            fontFamily: C.fontMono, fontSize: 9, color: C.t3,
            letterSpacing: ".06em",
          }}>
            supervisor plans · critique feedback · agent-data-log.json
          </span>
          <span style={{ flex: 1 }}/>
          <div style={{ display: "flex", gap: 4 }}>
            {ADL_KINDS.map(k => {
              const active = adlKind === k.key;
              return (
                <button key={k.key || "all"} onClick={() => setAdlKind(k.key)} style={{
                  padding: "4px 9px", borderRadius: 4,
                  border: `1px solid ${active ? (C.cyan || C.primary) : C.b1}`,
                  background: active ? `${C.cyan || C.primary}22` : "transparent",
                  color: active ? (C.cyan || C.primary) : C.t2,
                  fontFamily: C.fontMono, fontSize: 9, letterSpacing: ".08em",
                  cursor: "pointer",
                }}>{k.label}</button>
              );
            })}
          </div>
        </div>
        {adlError && (
          <div style={{
            background: `${C.red}11`, border: `1px solid ${C.red}55`,
            borderRadius: 6, padding: "8px 10px",
            fontFamily: C.fontMono, fontSize: 11, color: C.red,
          }}>Cannot reach /agent-data-log: {adlError}</div>
        )}
        {!adlError && adlEntries.length === 0 && (
          <div style={{
            fontFamily: C.fontMono, fontSize: 11, color: C.t3,
            letterSpacing: ".04em", padding: "4px 0",
          }}>No agent-data-log entries yet — runs from /chat will appear here.</div>
        )}
        <div style={{
          display: "flex", flexDirection: "column", gap: 6,
          maxHeight: 380, overflowY: "auto",
        }}>
          {adlEntries.map((e, i) => (
            <AgentDataLogRow key={`${e.timestamp}-${i}`} entry={e}/>
          ))}
        </div>
      </div>

      {/* Sessions list */}
      <div style={{ display: "flex", flexDirection: "column", gap: 10 }}>
        {loading && (
          <div style={{
            background: C.bg2, border: `1px dashed ${C.b1}`,
            borderRadius: 8, padding: "16px 18px",
            fontFamily: C.fontMono, fontSize: 11, color: C.t2,
          }}>Loading sessions…</div>
        )}
        {error && (
          <div style={{
            background: `${C.red}11`, border: `1px solid ${C.red}55`,
            borderRadius: 8, padding: "12px 14px",
            fontFamily: C.fontMono, fontSize: 11, color: C.red,
          }}>Cannot reach /sessions: {error}</div>
        )}
        {!loading && !error && sessions.length === 0 && (
          <div style={{
            background: C.bg2, border: `1px dashed ${C.b1}`,
            borderRadius: 8, padding: "16px 18px",
            fontFamily: C.fontMono, fontSize: 11, color: C.t2,
            letterSpacing: ".04em",
          }}>No sessions yet — ask a question in the chat to populate this log.</div>
        )}
        {sessions.map((s: any) => <SessionRow key={s.id} summary={s}/>)}
      </div>
    </div>
  );
}
