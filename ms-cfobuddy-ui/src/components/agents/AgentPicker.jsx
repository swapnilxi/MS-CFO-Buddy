import { useEffect, useRef, useState } from "react";
import { FALLBACK_AGENTS } from "./agents";
import { FALLBACK_WORKFLOWS } from "./workflows";
import { ICON_MAP, AGENT_ICON_KEY, WORKFLOW_ICON_KEY } from "../icons";

const API = import.meta.env.VITE_API_URL || "http://127.0.0.1:8000";
const CHIPS_COLLAPSED_HEIGHT = 56;

/* System agents that wrap every workflow run — not selectable on their own,
   shown in the workflow preview so the user can see who's orchestrating
   and learning across sessions. Info icon opens a description. */
const SYSTEM_AGENTS = [
  {
    id: "supervisor",
    name: "Supervisor",
    emoji: "🧠",
    icon: "brain",
    color: "#5B5FC7",
    info: "Plans the run before any specialist speaks: picks which agents to call, in what order, and what each one needs from the others. Re-plans mid-run if a specialist surfaces something unexpected.",
  },
  {
    id: "critique",
    name: "Critique",
    emoji: "📝",
    icon: "note",
    color: "#FFB900",
    info: "Reviews every session and writes the lessons to long-term memory — what worked, what missed, which agent's answer the user pushed back on. Future runs read this memory so the council gets sharper over time.",
  },
];

/**
 * Tabbed picker:
 *   AGENTS    — chip multi-select, overflow gradient + "+N more" pill
 *   WORKFLOWS — dropdown of preset agent bundles, click to apply
 *
 * Selecting a workflow sets `selected` to the workflow's agents — the
 * parent passes that array as `agents` on POST /chat. The dropdown also
 * suggests a `default_prompt` for the workflow so the user can run it
 * with one click.
 *
 * Props:
 *   selected         : string[]   — currently selected agent ids (controlled)
 *   onChange         : (ids) => void
 *   onWorkflowPrompt : (prompt) => void  — called when the user clicks "Use prompt"
 *   onWorkflowChange : (workflowId | "") => void  — called whenever the
 *     active workflow changes (selected, cleared, or auto-cleared because
 *     the user manually altered the agent selection). The parent uses
 *     this id to route the next /chat call through the LangGraph runner.
 */
export default function AgentPicker({
  selected, onChange, onWorkflowPrompt, onWorkflowChange,
}) {
  const [agents, setAgents]       = useState(FALLBACK_AGENTS);
  const [workflows, setWorkflows] = useState(FALLBACK_WORKFLOWS);
  const [tab, setTab]             = useState("agents"); // "agents" | "workflows"
  const [expanded, setExpanded]   = useState(false);
  const [activeWfId, setActiveWfId] = useState("");
  const [hiddenCount, setHiddenCount] = useState(0);
  const chipsRef = useRef(null);

  // Fetch live rosters
  useEffect(() => {
    let alive = true;
    fetch(API + "/agents")
      .then(r => r.ok ? r.json() : null)
      .then(d => { if (alive && d?.agents?.length) setAgents(d.agents); })
      .catch(() => {});
    fetch(API + "/workflows")
      .then(r => r.ok ? r.json() : null)
      .then(d => { if (alive && d?.workflows?.length) setWorkflows(d.workflows); })
      .catch(() => {});
    return () => { alive = false; };
  }, []);

  // Count chips below the visible row so we can show "+N more"
  useEffect(() => {
    if (tab !== "agents" || expanded) { setHiddenCount(0); return; }
    const el = chipsRef.current;
    if (!el) return;
    const measure = () => {
      const items = Array.from(el.children);
      if (!items.length) return setHiddenCount(0);
      const topOf0 = items[0].offsetTop;
      // a chip is "hidden" if it sits below the first row (different offsetTop)
      const firstRow = items.filter(it => it.offsetTop === topOf0).length;
      setHiddenCount(Math.max(items.length - firstRow, 0));
    };
    measure();
    const ro = new ResizeObserver(measure);
    ro.observe(el);
    return () => ro.disconnect();
  }, [agents, tab, expanded]);

  // Clear "active workflow" pill if the user manually changes the selection
  useEffect(() => {
    if (!activeWfId) return;
    const wf = workflows.find(w => w.id === activeWfId);
    if (!wf) return;
    const same = wf.agents.length === selected.length
      && wf.agents.every(a => selected.includes(a));
    if (!same) {
      setActiveWfId("");
      onWorkflowChange && onWorkflowChange("");
    }
  }, [selected, activeWfId, workflows, onWorkflowChange]);

  const toggle = (id) => {
    const next = selected.includes(id)
      ? selected.filter(x => x !== id)
      : [...selected, id];
    onChange(next);
  };

  const applyWorkflow = (wf) => {
    if (!wf) {
      onChange([]);
      setActiveWfId("");
      onWorkflowChange && onWorkflowChange("");
      return;
    }
    onChange(wf.agents);
    setActiveWfId(wf.id);
    onWorkflowChange && onWorkflowChange(wf.id);
  };

  const activeWorkflow = workflows.find(w => w.id === activeWfId);
  const activeCount = selected.length;

  return (
    <div style={{
      borderTop: "1px solid var(--b0)",
      background: "var(--bg1)",
      padding: "8px 13px 10px",
      display: "flex", flexDirection: "column", gap: 8,
    }}>
      {/* Header row: tabs + status */}
      <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
        <div style={{ display: "flex", gap: 0, background: "var(--bg2)",
                      border: "1px solid var(--b0)", borderRadius: 5,
                      padding: 2 }}>
          {[
            { key: "agents",    label: "AGENTS",    count: agents.length    },
            { key: "workflows", label: "WORKFLOWS", count: workflows.length },
          ].map(t => {
            const on = tab === t.key;
            return (
              <button key={t.key} onClick={() => setTab(t.key)}
                style={{
                  padding: "4px 9px", borderRadius: 4, border: "none",
                  cursor: "pointer",
                  background: on ? "var(--bg4)" : "transparent",
                  color: on ? "var(--blue3)" : "var(--t2)",
                  fontFamily: "var(--mono)", fontSize: 9, letterSpacing: ".1em",
                  fontWeight: on ? 700 : 400,
                  display: "flex", alignItems: "center", gap: 5,
                }}>
                <span>{t.label}</span>
                <span style={{ color: "var(--t3)" }}>{t.count}</span>
              </button>
            );
          })}
        </div>
        <span style={{ fontFamily: "var(--mono)", fontSize: 9, 
                       color: activeCount > 0 ? "var(--t0)" : "var(--t3)",
                       fontWeight: activeCount > 0 ? 600 : 400,
                       marginLeft: 4, display: "flex", alignItems: "center", gap: 6 }}>
          {activeCount === 0
            ? "default (AI Finance)"
            : activeWorkflow
              ? <>{(activeWorkflow.icon || WORKFLOW_ICON_KEY[activeWorkflow.id]) ? ICON_MAP[activeWorkflow.icon || WORKFLOW_ICON_KEY[activeWorkflow.id]]?.(11) : activeWorkflow.emoji} {activeWorkflow.name}</>
              : activeCount === 1
                ? "1 selected"
                : `${activeCount} selected · multi-agent`}
        </span>

        <div style={{ marginLeft: "auto", display: "flex", gap: 6 }}>
          {activeCount > 0 && (
            <button onClick={() => { onChange([]); setActiveWfId(""); }}
              title="Clear selection" style={resetBtn}>clear</button>
          )}
          {tab === "agents" && (hiddenCount > 0 || expanded) && (
            <button onClick={() => setExpanded(e => !e)}
              title={expanded ? "Collapse" : "Show more"}
              style={resetBtn}>
              {expanded ? "less ▴" : `+${hiddenCount} more ▾`}
            </button>
          )}
        </div>
      </div>

      {/* AGENTS tab: chip strip with overflow gradient */}
      {tab === "agents" && (
        <div style={{ position: "relative" }}>
          <div ref={chipsRef} style={{
            display: "flex", flexWrap: "wrap", gap: 5,
            maxHeight: expanded ? "none" : CHIPS_COLLAPSED_HEIGHT,
            overflow: "hidden",
          }}>
            {agents.map(a => {
              const on = selected.includes(a.id);
              return (
                <button key={a.id}
                  onClick={() => toggle(a.id)}
                  onDoubleClick={() => onChange([a.id])}
                  title={`${a.role} — ${a.one_liner}\n(double-click for solo)`}
                  style={{
                    display: "flex", alignItems: "center", gap: 5,
                    padding: "5px 9px", borderRadius: 6, cursor: "pointer",
                    fontFamily: "var(--mono)", fontSize: 10, lineHeight: 1.1,
                    color: on ? "#071510" : "var(--t1)",
                    background: on ? `${a.color}35` : "var(--bg2)",
                    border: `1px solid ${on ? a.color : "var(--b0)"}`,
                    fontWeight: on ? 700 : 400,
                    transition: "all .15s", whiteSpace: "nowrap",
                    boxShadow: on ? `0 0 0 1px ${a.color}55 inset` : "none",
                  }}>
                  <span style={{ fontSize: 11, display: "inline-flex", alignItems: "center" }}>{(a.icon || AGENT_ICON_KEY[a.id]) ? ICON_MAP[a.icon || AGENT_ICON_KEY[a.id]]?.(11) : a.emoji}</span>
                  <span>{a.name}</span>
                </button>
              );
            })}
          </div>
          {/* fade-out overlay when collapsed and there's overflow */}
          {!expanded && hiddenCount > 0 && (
            <div style={{
              position: "absolute", left: 0, right: 0, bottom: 0, height: 22,
              pointerEvents: "none",
              background: "linear-gradient(180deg, rgba(5,15,30,0) 0%, var(--bg1) 100%)",
            }}/>
          )}
        </div>
      )}

      {/* WORKFLOWS tab: dropdown + preview */}
      {tab === "workflows" && (
        <WorkflowPanel
          workflows={workflows}
          agents={agents}
          activeWfId={activeWfId}
          onSelect={applyWorkflow}
          onUsePrompt={onWorkflowPrompt}
        />
      )}
    </div>
  );
}

function WorkflowPanel({ workflows, agents, activeWfId, onSelect, onUsePrompt }) {
  const [wfId, setWfId] = useState(activeWfId || workflows[0]?.id || "");
  const [infoOpen, setInfoOpen] = useState("");
  useEffect(() => { if (activeWfId) setWfId(activeWfId); }, [activeWfId]);
  const wf = workflows.find(w => w.id === wfId) || workflows[0];
  if (!wf) {
    return <div style={{ fontFamily: "var(--mono)", fontSize: 9, color: "var(--t3)" }}>
      no workflows available
    </div>;
  }

  const agentsById = Object.fromEntries(agents.map(a => [a.id, a]));
  const applied = activeWfId === wf.id;

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 7 }}>
      {/* Dropdown */}
      <div style={{ display: "flex", alignItems: "center", gap: 7 }}>
        <select value={wf.id} onChange={e => setWfId(e.target.value)}
          style={{
            flex: 1, padding: "6px 9px",
            background: "var(--bg2)", border: `1px solid ${wf.color}55`,
            borderRadius: 5, color: "var(--t0)",
            fontFamily: "var(--mono)", fontSize: 11,
            cursor: "pointer", outline: "none",
          }}>
          {workflows.map(w => (
            <option key={w.id} value={w.id} style={{ background: "var(--bg2)", color: "var(--t0)" }}>
              {w.name}  ·  {w.agents.length} agents
            </option>
          ))}
        </select>
        <button onClick={() => onSelect(applied ? null : wf)}
          style={{
            padding: "6px 11px", borderRadius: 5, cursor: "pointer",
            background: applied ? `${wf.color}35` : wf.color,
            border: `1px solid ${wf.color}`,
            color: applied ? "#071510" : "#0a0f18",
            fontFamily: "var(--mono)", fontSize: 10, fontWeight: 700,
            letterSpacing: ".08em",
            boxShadow: applied ? `0 0 0 1px ${wf.color}55 inset` : "none",
          }}>
          {applied ? "APPLIED ✓" : "APPLY"}
        </button>
      </div>

      {/* Description + member agents */}
      <div style={{
        padding: "7px 9px", background: "var(--bg2)",
        border: `1px solid ${wf.color}33`,
        borderLeft: `2px solid ${wf.color}`,
        borderRadius: 5,
        display: "flex", flexDirection: "column", gap: 6,
      }}>
        <div style={{ fontFamily: "var(--mono)", fontSize: 10, color: "var(--t1)" }}>
          {wf.description}
        </div>
        <div style={{ display: "flex", flexWrap: "wrap", gap: 4, alignItems: "center" }}>
          {/* Supervisor + Critique wrap every workflow. Info icon on each
              opens a click-to-toggle tooltip describing the role. */}
          {SYSTEM_AGENTS.map(sa => {
            const open = infoOpen === sa.id;
            return (
              <span key={sa.id} style={{
                display: "inline-flex", alignItems: "center", gap: 3,
                padding: "2px 6px", borderRadius: 4,
                background: `${sa.color}1A`,
                border: `1px solid ${sa.color}55`,
                fontFamily: "var(--mono)", fontSize: 9, color: "var(--t0)",
                position: "relative",
              }}>
                <span style={{ display: "inline-flex", alignItems: "center" }}>{(sa.icon || AGENT_ICON_KEY[sa.id]) ? ICON_MAP[sa.icon || AGENT_ICON_KEY[sa.id]]?.(11) : sa.emoji}</span>
                <span>{sa.name}</span>
                <button
                  type="button"
                  onClick={() => setInfoOpen(open ? "" : sa.id)}
                  onBlur={() => setInfoOpen(o => o === sa.id ? "" : o)}
                  title={sa.info}
                  aria-label={`About ${sa.name}`}
                  style={{
                    marginLeft: 2,
                    width: 13, height: 13, borderRadius: "50%",
                    border: `1px solid ${sa.color}88`,
                    background: open ? sa.color : "transparent",
                    color: open ? "#0a0f18" : sa.color,
                    fontFamily: "var(--mono)", fontSize: 9, fontWeight: 700,
                    lineHeight: 1, cursor: "pointer", padding: 0,
                    display: "inline-flex", alignItems: "center", justifyContent: "center",
                  }}>
                  i
                </button>
                {open && (
                  <div style={{
                    position: "absolute", left: 0, top: "calc(100% + 4px)",
                    zIndex: 50, minWidth: 220, maxWidth: 280,
                    padding: "7px 9px", borderRadius: 5,
                    background: "var(--bg3)",
                    border: `1px solid ${sa.color}66`,
                    boxShadow: "0 6px 18px rgba(0,0,0,.35)",
                    fontFamily: "var(--mono)", fontSize: 10, lineHeight: 1.5,
                    color: "var(--t1)", whiteSpace: "normal",
                  }}>
                    <div style={{
                      fontWeight: 700, color: sa.color, marginBottom: 3,
                      letterSpacing: ".06em", textTransform: "uppercase",
                      fontSize: 9,
                    }}>{sa.name}</div>
                    {sa.info}
                  </div>
                )}
              </span>
            );
          })}
          <span style={{
            fontFamily: "var(--mono)", fontSize: 9, color: "var(--t3)",
            padding: "0 4px",
          }}>·</span>
          {wf.agents.map(aid => {
            const a = agentsById[aid] || { emoji: "•", name: aid, color: "var(--t3)" };
            return (
              <span key={aid} style={{
                display: "inline-flex", alignItems: "center", gap: 3,
                padding: "2px 6px", borderRadius: 4,
                background: "var(--bg3)", border: "1px solid var(--b0)",
                fontFamily: "var(--mono)", fontSize: 9, color: "var(--t1)",
              }}>
                <span style={{ display: "inline-flex", alignItems: "center" }}>{(a.icon || AGENT_ICON_KEY[a.id]) ? ICON_MAP[a.icon || AGENT_ICON_KEY[a.id]]?.(11) : a.emoji}</span><span>{a.name}</span>
              </span>
            );
          })}
        </div>
        {wf.default_prompt && onUsePrompt && (
          <div style={{ display: "flex", alignItems: "flex-start", gap: 6 }}>
            <span style={{
              fontFamily: "var(--mono)", fontSize: 9, color: "var(--t3)",
              letterSpacing: ".1em", paddingTop: 2,
            }}>PROMPT</span>
            <span style={{ flex: 1, fontFamily: "var(--mono)", fontSize: 10,
                           color: "var(--t2)", fontStyle: "italic" }}>
              "{wf.default_prompt}"
            </span>
            <button onClick={() => onUsePrompt(wf.default_prompt)}
              title="Drop this prompt into the input"
              style={{ ...resetBtn, color: wf.color, borderColor: `${wf.color}55` }}>
              use ↵
            </button>
          </div>
        )}
      </div>
    </div>
  );
}

const resetBtn = {
  background: "transparent",
  border: "1px solid var(--b0)",
  borderRadius: 4,
  padding: "2px 7px",
  fontFamily: "var(--mono)",
  fontSize: 9,
  color: "var(--t2)",
  cursor: "pointer",
  letterSpacing: ".06em",
};
