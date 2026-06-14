// @ts-nocheck
import { useEffect, useState } from "react";
import { FALLBACK_AGENTS } from "../../../components/agents/agents";
import { FALLBACK_WORKFLOWS } from "../../../components/agents/workflows";
import { C } from "./theme";
import { ICON_MAP } from "../../../components/icons";

const API = import.meta.env.VITE_API_URL || "http://127.0.0.1:8000";

const sectionLabel = {
  fontFamily: C.fontMono, fontSize: 9, color: C.t2,
  letterSpacing: ".12em", textTransform: "uppercase" as const,
  marginBottom: 10,
};

export default function AgentRosterView() {
  const [agents,    setAgents]    = useState(FALLBACK_AGENTS);
  const [workflows, setWorkflows] = useState(FALLBACK_WORKFLOWS);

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

  return (
    <div style={{
      padding: "22px 24px", display: "flex", flexDirection: "column", gap: 20,
      overflowY: "auto", height: "100%",
      color: C.t0, fontFamily: C.fontUi,
    }}>
      {/* Page header */}
      <div style={{ display: "flex", alignItems: "flex-end", justifyContent: "space-between" }}>
        <div>
          <h1 style={{
            fontSize: 20, fontWeight: 800, color: C.heading,
            letterSpacing: "-.02em",
          }}>Agents Available</h1>
          <p style={{
            fontFamily: C.fontMono, fontSize: 9, color: C.t2,
            letterSpacing: ".12em", marginTop: 4, textTransform: "uppercase",
          }}>
            CFO COUNCIL · MULTI-AGENT DISPATCH
          </p>
        </div>
        <div style={{ display: "flex", gap: 8 }}>
          <Stat label="AGENTS"    value={agents.length}/>
          <Stat label="WORKFLOWS" value={workflows.length}/>
        </div>
      </div>

      {/* AGENTS */}
      <section>
        <div style={sectionLabel}>Agents</div>
        <div style={{
          display: "grid", gridTemplateColumns: "repeat(auto-fill, minmax(280px, 1fr))",
          gap: 10,
        }}>
          {agents.map(a => (
            <div key={a.id}
              style={{
                background: C.bg2, border: `1px solid ${C.b0}`,
                borderTop: `2px solid ${a.color}`,
                borderRadius: 10, padding: "12px 14px",
                display: "flex", flexDirection: "column", gap: 6,
                transition: "all .15s",
              }}
              onMouseEnter={e => {
                e.currentTarget.style.borderColor = C.b2;
                e.currentTarget.style.borderTopColor = a.color;
                e.currentTarget.style.transform = "translateY(-1px)";
              }}
              onMouseLeave={e => {
                e.currentTarget.style.borderColor = C.b0;
                e.currentTarget.style.borderTopColor = a.color;
                e.currentTarget.style.transform = "";
              }}>
              <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
                <div style={{
                  width: 28, height: 28, borderRadius: 8,
                  background: `${a.color}22`, border: `1px solid ${a.color}44`,
                  display: "flex", alignItems: "center", justifyContent: "center",
                  fontSize: 14, flexShrink: 0,
                }}>{a.icon ? ICON_MAP[a.icon]?.(16) : a.emoji}</div>
                <div style={{ display: "flex", flexDirection: "column", minWidth: 0 }}>
                  <span style={{
                    fontSize: 13, fontWeight: 700, color: C.heading,
                    lineHeight: 1.1, whiteSpace: "nowrap", overflow: "hidden", textOverflow: "ellipsis",
                  }}>{a.name}</span>
                  <span style={{
                    fontFamily: C.fontMono, fontSize: 9, color: a.color,
                    letterSpacing: ".08em", textTransform: "uppercase",
                    marginTop: 3,
                  }}>{a.role}</span>
                </div>
              </div>
              <p style={{ fontSize: 11.5, lineHeight: 1.6, color: C.t1 }}>{a.one_liner}</p>
              <div style={{ display: "flex", gap: 4, flexWrap: "wrap", marginTop: 2 }}>
                {(a.tags || []).map(t => (
                  <span key={t} style={{
                    fontFamily: C.fontMono, fontSize: 8, color: C.t2,
                    padding: "2px 7px", background: C.bg3,
                    border: `1px solid ${C.b0}`, borderRadius: 4,
                    letterSpacing: ".06em",
                  }}>{t}</span>
                ))}
              </div>
            </div>
          ))}
        </div>
      </section>

      {/* WORKFLOWS */}
      <section>
        <div style={sectionLabel}>Workflows</div>
        <div style={{
          display: "grid", gridTemplateColumns: "repeat(auto-fill, minmax(320px, 1fr))",
          gap: 10,
        }}>
          {workflows.map(w => (
            <div key={w.id}
              style={{
                background: C.bg2, border: `1px solid ${C.b0}`,
                borderTop: `2px solid ${w.color}`,
                borderRadius: 10, padding: "12px 14px",
                display: "flex", flexDirection: "column", gap: 8,
              }}>
              <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
                <span style={{ display: "inline-flex", alignItems: "center" }}>{w.icon ? ICON_MAP[w.icon]?.(20) : w.emoji}</span>
                <span style={{
                  fontSize: 13, fontWeight: 700, color: C.heading,
                }}>{w.name}</span>
                <span style={{
                  marginLeft: "auto", fontFamily: C.fontMono, fontSize: 9,
                  color: w.color, letterSpacing: ".08em",
                }}>{w.agents.length} AGENTS</span>
              </div>
              <p style={{ fontSize: 11.5, lineHeight: 1.6, color: C.t1 }}>{w.description}</p>

              {w.default_prompt && (
                <div style={{
                  fontFamily: C.fontMono, fontSize: 10, color: C.t2,
                  fontStyle: "italic", padding: "7px 9px",
                  background: C.bg3, border: `1px solid ${C.b0}`,
                  borderLeft: `2px solid ${w.color}55`,
                  borderRadius: 5,
                }}>“{w.default_prompt}”</div>
              )}
            </div>
          ))}
        </div>
      </section>
    </div>
  );
}

function Stat({ label, value }) {
  return (
    <div style={{
      background: C.bg2, border: `1px solid ${C.b0}`,
      borderTop: `2px solid ${C.primary}`,
      borderRadius: 10, padding: "8px 14px",
      display: "flex", flexDirection: "column", gap: 2, minWidth: 70,
    }}>
      <span style={{
        fontFamily: C.fontMono, fontSize: 9, color: C.t2,
        letterSpacing: ".12em",
      }}>{label}</span>
      <span style={{
        fontFamily: C.fontMono, fontSize: 18, fontWeight: 700,
        color: C.heading, lineHeight: 1,
      }}>{value}</span>
    </div>
  );
}
