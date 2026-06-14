// @ts-nocheck
import { useState, useCallback, useEffect, useMemo } from "react";
import { C } from "./theme";
import { FALLBACK_AGENTS } from "../../../components/agents/agents";
import { FALLBACK_SKILLS, SKILL_CATEGORIES } from "./skills/skills";
import { ICON_MAP } from "../../../components/icons";

const API = import.meta.env.VITE_API_URL || "http://127.0.0.1:8000";

/**
 * Interactive how-to map. Renders the CFO Buddy feature tree as an
 * expandable mindmap: click a branch to expand or collapse it, click any
 * node to see a description on the right. The data is hand-curated rather
 * than introspected from routes so we can write a real guide rather than
 * just a flat list.
 *
 * Layout: recursive flex tree. Each parent draws its children as a column
 * indented to the right, with a dashed vertical line acting as the visual
 * branch and a short horizontal "tick" connecting each child to that line.
 * No SVG layout pass needed — flexbox handles spacing automatically.
 */

const TREE = {
  id: "root",
  name: "CFO Buddy",
  icon: "briefcase",
  color: "#0078D4",
  description:
    "A multi-agent finance copilot for Microsoft. CEOs get a daily action feed and approvals; CFOs get the analytical depth. Both share the same chat surface and underlying agents. Click any branch to explore how a piece of the product works.",
  children: [
    {
      id: "ceo",
      name: "CEO View",
      icon: "target",
      color: "#FFB900",
      description:
        "The default landing experience. Focused on what the CEO needs in 30 seconds: today's headline metrics, what action items are open, and what the CFO has said about them. Optimised for skim-then-act.",
      children: [
        {
          id: "ceo-dashboard",
          name: "Command Center",
          icon: "barChart",
          description:
            "Top of the CEO view. KPI tiles (Revenue, Microsoft Cloud revenue, Burn, Runway) with sparklines + deltas, paired with two charts (Group revenue trend, Revenue by vertical) and a Vertical Breakdown block for Intelligent Cloud / Productivity & Business Processes / More Personal Computing.",
          children: [
            {
              id: "ceo-kpis",
              name: "KPI tiles",
              description:
                "Four cards across the top: Total Revenue, Net Revenue, Monthly Burn, Cash Runway. Each shows the latest value, a 6-month sparkline, and a green/red delta vs. the prior month.",
            },
            {
              id: "ceo-vertical",
              name: "Vertical breakdown",
              description:
                "Intelligent Cloud / Productivity & Business Processes / More Personal Computing rows with summary pills, a green/yellow signal dot, and a 'VIEW FULL →' jump to that vertical's dedicated tab. Each row expands to show a 6-month trend chart inline.",
            },
            {
              id: "ceo-charts",
              name: "Trend charts",
              description:
                "Group revenue trend (area chart) + Revenue by vertical (donut). Both use the brand blue for revenue and per-vertical colors for the split. Tooltips show exact figures on hover.",
            },
          ],
        },
        {
          id: "ceo-actions",
          name: "Action Recommendations",
          icon: "checkmark",
          description:
            "Card below the Vertical Breakdown showing the day's CEO action items. Each item has a priority strip (high/med/low) and a comment icon — click the icon to open the popup.",
          children: [
            {
              id: "ceo-actions-priority",
              name: "Priority strip",
              description:
                "Color-coded left border on each action: red for high, amber for medium, green for low. The priority label sits above the action text in the same color.",
            },
            {
              id: "ceo-actions-cfo",
              name: "CFO comment (popup)",
              description:
                "When a CFO has reviewed an action, the comment icon is green and clicking it opens a modal with the CFO's note. The action title and priority are echoed at the top of the popup.",
            },
            {
              id: "ceo-actions-ai",
              name: "AI fallback recommendation",
              description:
                "When no CFO comment exists yet, the icon is amber and the popup shows an AI-generated recommendation instead — flagged as 'AI Recommendation · No CFO comment yet' so the CEO knows the source.",
            },
            {
              id: "ceo-actions-request",
              name: "Request CFO approval",
              description:
                "Bottom CTA in the popup. Reads 'REQUEST CFO COMMENT →' if there's no comment yet, 'REQUEST CFO APPROVAL →' if there is. After click it locks to '✓ REQUEST SENT TO CFO' for this session.",
            },
          ],
        },
        {
          id: "ceo-recent",
          name: "Recent Actions",
          icon: "history",
          description:
            "Sibling card on the right. Shows the last 7 days of actions taken — approvals, pricing changes, paused programs. Each row has a status pill and a timestamp. Click any row to open the detail modal.",
          children: [
            {
              id: "ceo-recent-status",
              name: "Status pill",
              description:
                "Green DONE, amber REVIEW, blue PENDING. The pill includes a colored dot so it reads at a glance even at low contrast.",
            },
            {
              id: "ceo-recent-detail",
              name: "Detail modal",
              description:
                "Four sections: Insight (one-line takeaway), Description (the actual change + amounts), Status (as the pill), and AI Analysis (a longer commentary on the impact, monitoring suggestions, and next steps).",
            },
          ],
        },
        {
          id: "ceo-chat",
          name: "Ask CFO Buddy (chat)",
          icon: "chat",
          description:
            "Right-hand chat panel. Always available, collapsible. Pick agents or a workflow below the message list, then type or speak a question.",
          children: [
            {
              id: "ceo-chat-faqs",
              name: "TRY ASKING (saved questions)",
              description:
                "Collapsible FAQ panel above the agent picker. Click any saved question to send it. Add your own with the SAVE button — persisted server-side in SQLite (backend/data/faqs.sqlite) so they survive reload and are shared across browsers.",
            },
            {
              id: "ceo-chat-agents",
              name: "Agents picker",
              description:
                "Toggle individual agents on/off (multi-select) or apply a preset workflow. The chat fans out the prompt to whichever agents are selected and returns one card per agent reply.",
            },
            {
              id: "ceo-chat-voice",
              name: "Voice mode",
              description:
                "Click the mic icon to start a bidirectional voice session via AWS Nova Sonic. Real-time transcription appears inline in the chat. The pill in the status strip shows LISTENING / SPEAKING / PROCESSING.",
            },
            {
              id: "ceo-chat-upload",
              name: "File upload",
              description:
                "Upload a PDF / DOCX / CSV / XLSX / image. The backend extracts text (pdfplumber, python-docx, OCR via pytesseract) and the LLM summarises it from a CFO perspective.",
            },
          ],
        },
      ],
    },
    {
      id: "cfo",
      name: "CFO View",
      icon: "trendingUp",
      color: "#107C10",
      description:
        "The analytical depth. Same shell, but the CFO spends more time in Financial Simulation, the list of agents available, and the approval queue surfacing CEO requests.",
      children: [
        {
          id: "cfo-unit-econ",
          name: "Financial Simulation",
          icon: "chartPie",
          description:
            "Dedicated tab. CAC, LTV, payback, churn, margin trends, monthly burn and runway. Pulls from the same metrics block the chat returns, so chat-driven scenario changes are reflected here automatically.",
        },
        {
          id: "cfo-roster",
          name: "list of agents available",
          icon: "bot",
          description:
            "Browse all agents: Financial Strategist, Capital Allocator, Risk Manager, Growth Analyst, Unit Economics Agent. Each card explains what the agent does and what tools it has access to.",
        },
        {
          id: "cfo-approvals",
          name: "Approve & Comment",
          icon: "edit",
          description:
            "Queue of pending CEO requests (the 'Request CFO Comment / Approval' button on the CEO side fills this). Each entry shows the action, AI recommendation, and an inline editor for the CFO's response.",
        },
        {
          id: "cfo-skills",
          name: "list of skills available",
          icon: "puzzle",
          description:
            "Reusable analytical playbooks (e.g. 'price-change simulation', 'runway scenario'). Pick a skill and the relevant agents are pre-selected for you.",
        },
      ],
    },
    {
      id: "setup",
      name: "Setup & Config",
      icon: "gear",
      color: "#5B5FC7",
      description:
        "Where to point the model, voice, and credentials. The Settings modal (gear icon in the sidebar) is the single entry point.",
      children: [
        {
          id: "setup-model",
          name: "Model · AWS Bedrock + DeepSeek",
          icon: "brain",
          description:
            "Default provider is AWS Bedrock with deepseek.v3.2. Switch in Settings → Model. Other Bedrock models, Ollama (local), Anthropic, or OpenAI are also selectable. Setting LLM_PROVIDER + BEDROCK_MODEL_ID env vars on the backend mirrors this.",
        },
        {
          id: "setup-voice",
          name: "Voice · Nova Sonic",
          icon: "microphone",
          description:
            "Voice mode uses amazon.nova-sonic-v1:0 over a WebSocket (/ws). Settings → Voice picks the voice (Matthew/Tiffany/Amy) and AWS region. The backend voice_engine/ module owns the stream.",
        },
        {
          id: "setup-keys",
          name: "API Keys",
          icon: "key",
          description:
            "Stored in browser localStorage (Microsoft-settings-v1) — never logged. For production use server-side env vars instead; the localStorage path is for quick local testing.",
        },
        {
          id: "setup-profile",
          name: "Profile",
          icon: "people",
          description:
            "Name, role (CEO / CFO / etc.), email, timezone. Used in the chat header and threaded into agent context so replies are addressed to you.",
        },
      ],
    },
  ],
};

/* Branch indent + connector geometry. Tuned so the dashed branch line is
   visible without crowding the labels. */
const INDENT_PX = 40;
const ROW_GAP   = 10;
const TICK_LEN  = 26;

function TreeBranch({ node, depth, expanded, onToggle, onSelect, selectedId, inheritedColor }) {
  const isExpanded = expanded[node.id];
  const hasChildren = !!(node.children && node.children.length);
  const isSelected = selectedId === node.id;
  /* Root and top-level children carry their own color, deeper nodes inherit
     from their nearest colored ancestor — keeps the tree visually grouped. */
  const color = node.color || inheritedColor || C.primary;

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: ROW_GAP }}>
      {/* Node row */}
      <div style={{ display: "flex", alignItems: "center", position: "relative" }}>
        {/* horizontal tick from the parent's vertical line into this node.
            Only rendered for non-root nodes; depth > 0. */}
        {depth > 0 && (
          <div style={{
            position: "absolute", left: -TICK_LEN, top: "50%",
            width: TICK_LEN, height: 1,
            borderTop: `1px dashed ${C.b1}`,
          }}/>
        )}

        <button
          type="button"
          onClick={() => {
            onSelect(node.id);
            if (hasChildren) onToggle(node.id);
          }}
          style={{
            display: "flex", alignItems: "center", gap: 8,
            padding: "8px 13px", borderRadius: 999,
            background: isSelected ? `${color}1F` : C.bg2,
            border: `1px solid ${isSelected ? color : C.b0}`,
            color: isSelected ? color : C.t0,
            cursor: "pointer",
            fontFamily: C.fontUi, fontSize: 13, fontWeight: depth === 0 ? 700 : 500,
            transition: "all .15s",
            boxShadow: isSelected ? `0 0 0 4px ${color}1A` : "none",
            whiteSpace: "nowrap",
          }}
          onMouseEnter={e => {
            if (isSelected) return;
            e.currentTarget.style.borderColor = `${color}88`;
            e.currentTarget.style.color = color;
          }}
          onMouseLeave={e => {
            if (isSelected) return;
            e.currentTarget.style.borderColor = C.b0;
            e.currentTarget.style.color = C.t0;
          }}>
          {node.icon ? <span style={{ display: "inline-flex", alignItems: "center" }}>{ICON_MAP[node.icon]?.(14)}</span> : node.emoji && <span style={{ fontSize: 14 }}>{node.emoji}</span>}
          <span>{node.name}</span>
          {hasChildren && (
            <span style={{
              fontFamily: C.fontMono, fontSize: 9,
              color: isSelected ? color : C.t3,
              letterSpacing: ".05em",
              marginLeft: 4,
              transform: isExpanded ? "rotate(90deg)" : "rotate(0deg)",
              transition: "transform .15s",
            }}>▶</span>
          )}
        </button>
      </div>

      {/* Children — only when expanded. Left dashed border is the branch line. */}
      {hasChildren && isExpanded && (
        <div style={{
          marginLeft: INDENT_PX,
          paddingLeft: TICK_LEN,
          borderLeft: `1px dashed ${C.b1}`,
          display: "flex", flexDirection: "column", gap: ROW_GAP,
          position: "relative",
        }}>
          {node.children.map(child => (
            <TreeBranch
              key={child.id}
              node={child}
              depth={depth + 1}
              expanded={expanded}
              onToggle={onToggle}
              onSelect={onSelect}
              selectedId={selectedId}
              inheritedColor={color}
            />
          ))}
        </div>
      )}
    </div>
  );
}

function flattenById(node, acc = {}) {
  acc[node.id] = node;
  (node.children || []).forEach(c => flattenById(c, acc));
  return acc;
}

function AgentRosterList({ agents }) {
  if (!agents || agents.length === 0) {
    return (
      <div style={{
        fontFamily: C.fontMono, fontSize: 10, color: C.t3, letterSpacing: ".06em",
      }}>No agents available.</div>
    );
  }
  return (
    <>
      <div style={{
        fontFamily: C.fontMono, fontSize: 9, color: C.t2,
        letterSpacing: ".12em", textTransform: "uppercase", marginTop: 4,
      }}>Agents · {agents.length}</div>
      <div style={{ display: "flex", flexDirection: "column", gap: 6 }}>
        {agents.map(a => (
          <div key={a.id}
            style={{
              display: "flex", alignItems: "flex-start", gap: 9,
              padding: "9px 11px", borderRadius: 8,
              background: C.bg2, border: `1px solid ${C.b0}`,
              borderLeft: `3px solid ${a.color || C.primary}`,
            }}>
            <span style={{ fontSize: 16, lineHeight: 1.1, display: "inline-flex" }}>{a.icon ? ICON_MAP[a.icon]?.(16) : a.emoji || "•"}</span>
            <div style={{ flex: 1, minWidth: 0 }}>
              <div style={{
                fontFamily: C.fontUi, fontSize: 12.5, fontWeight: 600,
                color: C.heading, lineHeight: 1.3,
              }}>{a.name}</div>
              {a.role && (
                <div style={{
                  fontFamily: C.fontMono, fontSize: 9, color: a.color || C.t2,
                  letterSpacing: ".06em", marginTop: 2, textTransform: "uppercase",
                }}>{a.role}</div>
              )}
              {a.one_liner && (
                <div style={{
                  fontFamily: C.fontUi, fontSize: 11.5, color: C.t1,
                  lineHeight: 1.5, marginTop: 4,
                }}>{a.one_liner}</div>
              )}
            </div>
          </div>
        ))}
      </div>
    </>
  );
}

function SkillCatalogList({ skills }) {
  /* Group by category so the list reads like a real catalog rather than
     a flat dump. Categories without entries are skipped automatically. */
  const grouped = useMemo(() => {
    const map = {};
    for (const s of skills) {
      const k = s.category || "other";
      if (!map[k]) map[k] = [];
      map[k].push(s);
    }
    return map;
  }, [skills]);

  if (!skills || skills.length === 0) {
    return (
      <div style={{
        fontFamily: C.fontMono, fontSize: 10, color: C.t3, letterSpacing: ".06em",
      }}>No skills available.</div>
    );
  }

  const order = Object.keys(SKILL_CATEGORIES || {});
  const categoryKeys = [
    ...order.filter(k => grouped[k]),
    ...Object.keys(grouped).filter(k => !order.includes(k)),
  ];

  return (
    <>
      <div style={{
        fontFamily: C.fontMono, fontSize: 9, color: C.t2,
        letterSpacing: ".12em", textTransform: "uppercase", marginTop: 4,
      }}>Skills · {skills.length}</div>

      {categoryKeys.map(catKey => {
        const meta = (SKILL_CATEGORIES && SKILL_CATEGORIES[catKey]) || {
          label: catKey, color: C.primary, emoji: "•",
        };
        return (
          <div key={catKey} style={{ display: "flex", flexDirection: "column", gap: 6 }}>
            <div style={{
              display: "flex", alignItems: "center", gap: 7,
              fontFamily: C.fontMono, fontSize: 9, color: meta.color,
              letterSpacing: ".1em", textTransform: "uppercase",
              marginTop: 8,
            }}>
              <span style={{ fontSize: 12 }}>{meta.emoji}</span>
              <span>{meta.label}</span>
              <span style={{ color: C.t3 }}>· {grouped[catKey].length}</span>
            </div>
            {grouped[catKey].map(s => (
              <div key={s.id}
                style={{
                  display: "flex", alignItems: "flex-start", gap: 9,
                  padding: "9px 11px", borderRadius: 8,
                  background: C.bg2, border: `1px solid ${C.b0}`,
                  borderLeft: `3px solid ${meta.color}`,
                }}>
                <span style={{ fontSize: 16, lineHeight: 1.1 }}>{s.icon || "•"}</span>
                <div style={{ flex: 1, minWidth: 0 }}>
                  <div style={{
                    fontFamily: C.fontUi, fontSize: 12.5, fontWeight: 600,
                    color: C.heading, lineHeight: 1.3,
                  }}>{s.name}</div>
                  {s.description && (
                    <div style={{
                      fontFamily: C.fontUi, fontSize: 11.5, color: C.t1,
                      lineHeight: 1.5, marginTop: 3,
                    }}>{s.description}</div>
                  )}
                  {s.example && (
                    <div style={{
                      fontFamily: C.fontMono, fontSize: 9.5, color: C.t2,
                      letterSpacing: ".03em", marginTop: 5,
                      fontStyle: "italic",
                    }}>e.g. "{s.example}"</div>
                  )}
                </div>
              </div>
            ))}
          </div>
        );
      })}
    </>
  );
}

export default function MindmapView() {
  /* Root + first-level branches start expanded so the user lands on a
     readable map rather than a single bubble. Anything deeper waits for
     a click. */
  const [expanded, setExpanded] = useState(() => ({
    root: true, ceo: true, cfo: true, setup: true,
  }));
  const [selectedId, setSelectedId] = useState("root");

  /* Pull live agents + skills from the backend; fall back to the bundled
     constants if either endpoint is unreachable. Only matters when the
     user selects cfo-roster / cfo-skills — but we fetch once up-front so
     the list is instant when they click. */
  const [agents, setAgents] = useState(FALLBACK_AGENTS);
  const [skills, setSkills] = useState(FALLBACK_SKILLS);
  useEffect(() => {
    let alive = true;
    fetch(API + "/agents")
      .then(r => r.ok ? r.json() : null)
      .then(d => { if (alive && Array.isArray(d?.agents) && d.agents.length) setAgents(d.agents); })
      .catch(() => {});
    fetch(API + "/skills")
      .then(r => r.ok ? r.json() : null)
      .then(d => { if (alive && Array.isArray(d?.skills) && d.skills.length) setSkills(d.skills); })
      .catch(() => {});
    return () => { alive = false; };
  }, []);

  const toggle = useCallback((id) => {
    setExpanded(e => ({ ...e, [id]: !e[id] }));
  }, []);

  const expandAll = () => {
    const all = {};
    const walk = (n) => { all[n.id] = true; (n.children || []).forEach(walk); };
    walk(TREE);
    setExpanded(all);
  };
  const collapseAll = () => {
    setExpanded({ root: true });
  };

  const lookup = flattenById(TREE);
  const selected = lookup[selectedId] || TREE;

  return (
    <div style={{
      display: "grid", gridTemplateColumns: "1fr 320px",
      height: "100%", overflow: "hidden",
      fontFamily: C.fontUi, color: C.t0,
    }}>
      {/* Tree pane */}
      <div style={{
        display: "flex", flexDirection: "column",
        overflow: "hidden", borderRight: `1px solid ${C.b0}`,
      }}>
        {/* Header */}
        <div style={{
          padding: "18px 24px 14px",
          borderBottom: `1px solid ${C.b0}`,
          display: "flex", alignItems: "center", gap: 12,
        }}>
          <div>
            <h1 style={{
              fontFamily: C.fontDisplay, fontSize: 20, fontWeight: 800,
              color: C.heading, letterSpacing: "-.02em",
            }}>How To Guide</h1>
            <p style={{
              fontFamily: C.fontMono, fontSize: 9, color: C.t2,
              letterSpacing: ".12em", marginTop: 3,
            }}>CLICK ANY BRANCH · EXPLORE WHAT'S INSIDE</p>
          </div>
          <div style={{ flex: 1 }}/>
          <button onClick={expandAll}
            style={{
              padding: "6px 11px", borderRadius: 6,
              background: "transparent", border: `1px solid ${C.b0}`,
              fontFamily: C.fontMono, fontSize: 10, color: C.t2,
              letterSpacing: ".06em", cursor: "pointer",
            }}
            onMouseEnter={e => { e.currentTarget.style.borderColor = C.b2; e.currentTarget.style.color = C.t0; }}
            onMouseLeave={e => { e.currentTarget.style.borderColor = C.b0; e.currentTarget.style.color = C.t2; }}>
            EXPAND ALL
          </button>
          <button onClick={collapseAll}
            style={{
              padding: "6px 11px", borderRadius: 6,
              background: "transparent", border: `1px solid ${C.b0}`,
              fontFamily: C.fontMono, fontSize: 10, color: C.t2,
              letterSpacing: ".06em", cursor: "pointer",
            }}
            onMouseEnter={e => { e.currentTarget.style.borderColor = C.b2; e.currentTarget.style.color = C.t0; }}
            onMouseLeave={e => { e.currentTarget.style.borderColor = C.b0; e.currentTarget.style.color = C.t2; }}>
            COLLAPSE
          </button>
        </div>

        {/* Tree canvas */}
        <div style={{
          flex: 1, overflow: "auto", padding: "22px 28px 40px",
        }}>
          <TreeBranch
            node={TREE}
            depth={0}
            expanded={expanded}
            onToggle={toggle}
            onSelect={setSelectedId}
            selectedId={selectedId}
            inheritedColor={C.primary}
          />
        </div>
      </div>

      {/* Detail pane */}
      <div style={{
        display: "flex", flexDirection: "column",
        background: C.bg1, overflow: "hidden",
      }}>
        <div style={{
          padding: "18px 22px 12px", borderBottom: `1px solid ${C.b0}`,
        }}>
          <div style={{
            fontFamily: C.fontMono, fontSize: 9, color: C.t3,
            letterSpacing: ".12em", marginBottom: 6,
          }}>SELECTED</div>
          <div style={{
            display: "flex", alignItems: "center", gap: 10,
          }}>
            {selected.icon ? (
              <span style={{ display: "inline-flex", alignItems: "center", color: selected.color }}>{ICON_MAP[selected.icon]?.(22)}</span>
            ) : selected.emoji && (
              <span style={{ fontSize: 22 }}>{selected.emoji}</span>
            )}
            <h2 style={{
              fontFamily: C.fontDisplay, fontSize: 17, fontWeight: 700,
              color: C.heading, letterSpacing: "-.01em", lineHeight: 1.25,
            }}>{selected.name}</h2>
          </div>
        </div>

        <div style={{
          flex: 1, overflowY: "auto",
          padding: "16px 22px 22px",
          display: "flex", flexDirection: "column", gap: 14,
        }}>
          <p style={{
            fontFamily: C.fontUi, fontSize: 13, color: C.t1, lineHeight: 1.65,
          }}>{selected.description || "Click any node in the tree to see what it does."}</p>

          {/* Custom renderers — for these two node ids, render the live list
              instead of the generic "What's inside" placeholder. */}
          {selected.id === "cfo-roster" && (
            <AgentRosterList agents={agents}/>
          )}
          {selected.id === "cfo-skills" && (
            <SkillCatalogList skills={skills}/>
          )}

          {selected.id !== "cfo-roster" && selected.id !== "cfo-skills" &&
           selected.children && selected.children.length > 0 && (
            <>
              <div style={{
                fontFamily: C.fontMono, fontSize: 9, color: C.t2,
                letterSpacing: ".12em", textTransform: "uppercase",
                marginTop: 4,
              }}>What's inside · {selected.children.length}</div>
              <div style={{ display: "flex", flexDirection: "column", gap: 6 }}>
                {selected.children.map(c => (
                  <button
                    key={c.id}
                    onClick={() => {
                      setSelectedId(c.id);
                      setExpanded(e => ({ ...e, [c.id]: true, [selected.id]: true }));
                    }}
                    style={{
                      display: "flex", alignItems: "center", gap: 8,
                      padding: "8px 11px", borderRadius: 7,
                      background: C.bg2, border: `1px solid ${C.b0}`,
                      cursor: "pointer", textAlign: "left",
                      fontFamily: C.fontUi, fontSize: 12, color: C.t1,
                      transition: "all .15s",
                    }}
                    onMouseEnter={e => {
                      e.currentTarget.style.borderColor = C.b2;
                      e.currentTarget.style.color = C.heading;
                    }}
                    onMouseLeave={e => {
                      e.currentTarget.style.borderColor = C.b0;
                      e.currentTarget.style.color = C.t1;
                    }}>
                    {c.icon ? <span style={{ display: "inline-flex", alignItems: "center" }}>{ICON_MAP[c.icon]?.(13)}</span> : c.emoji && <span style={{ fontSize: 13 }}>{c.emoji}</span>}
                    <span style={{ flex: 1 }}>{c.name}</span>
                    <span style={{
                      fontFamily: C.fontMono, fontSize: 9, color: C.t3,
                    }}>›</span>
                  </button>
                ))}
              </div>
            </>
          )}
        </div>
      </div>
    </div>
  );
}
