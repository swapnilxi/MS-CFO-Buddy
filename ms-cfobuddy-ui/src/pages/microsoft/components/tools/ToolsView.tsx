// @ts-nocheck
import { useEffect, useState, useMemo } from "react";
import { C } from "../theme";
import { FALLBACK_TOOLS, TOOL_CATEGORIES, LANGUAGE_META } from "./tools";
import { FluentIcon } from "../../../../components/icons";

const API = import.meta.env.VITE_API_URL || "http://127.0.0.1:8000";

export default function ToolsView() {
  const [tools, setTools]       = useState(FALLBACK_TOOLS);
  const [category, setCategory] = useState<string>("all");
  const [query, setQuery]       = useState("");

  // If the backend ever exposes /tools we override the fallback at runtime.
  // The endpoint is intentionally optional — the catalog ships statically so
  // the page renders even with the backend offline.
  useEffect(() => {
    let alive = true;
    fetch(API + "/tools")
      .then(r => r.ok ? r.json() : null)
      .then(d => { if (alive && d?.tools?.length) setTools(d.tools); })
      .catch(() => {});
    return () => { alive = false; };
  }, []);

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    return tools.filter(t =>
      (category === "all" || t.category === category) &&
      (!q || t.name.toLowerCase().includes(q)
          || t.description.toLowerCase().includes(q)
          || t.id.toLowerCase().includes(q))
    );
  }, [tools, category, query]);

  const counts = useMemo(() => {
    const out: Record<string, number> = { all: tools.length };
    for (const t of tools) out[t.category] = (out[t.category] || 0) + 1;
    return out;
  }, [tools]);

  return (
    <div style={{
      padding: "22px 24px", display: "flex", flexDirection: "column", gap: 20,
      overflowY: "auto", height: "100%",
      color: C.t0, fontFamily: C.fontUi,
    }}>
      {/* Page header */}
      <div style={{ display: "flex", alignItems: "flex-end", justifyContent: "space-between", gap: 12 }}>
        <div>
          <h1 style={{
            fontFamily: C.fontDisplay, fontSize: 20, fontWeight: 800,
            color: C.heading, letterSpacing: "-.02em",
          }}>Tools Available</h1>
          <p style={{
            fontFamily: C.fontMono, fontSize: 9, color: C.t2,
            letterSpacing: ".12em", marginTop: 4, textTransform: "uppercase",
          }}>
            {tools.length} TOOLS · BACKEND/TOOLS/*.py
          </p>
        </div>

        <input
          type="text"
          value={query}
          onChange={e => setQuery(e.target.value)}
          placeholder="Search tools…"
          style={{
            width: 220, padding: "8px 12px",
            background: C.bg2, border: `1px solid ${C.b0}`,
            borderRadius: 8, color: C.t0,
            fontFamily: C.fontUi, fontSize: 12, outline: "none",
            transition: "border-color .15s",
          }}
          onFocus={e => e.target.style.borderColor = C.b2}
          onBlur={e => e.target.style.borderColor = C.b0}
        />
      </div>

      {/* Category filter pills */}
      <div style={{ display: "flex", gap: 6, flexWrap: "wrap" }}>
        <CategoryPill
          active={category === "all"}
          color={C.primary}
          icon="circleDot"
          label="All"
          count={counts.all || 0}
          onClick={() => setCategory("all")}
        />
        {Object.entries(TOOL_CATEGORIES).map(([key, cat]) => (
          <CategoryPill
            key={key}
            active={category === key}
            color={cat.color}
            icon={cat.icon}
            label={cat.label}
            count={counts[key] || 0}
            onClick={() => setCategory(key)}
          />
        ))}
      </div>

      {/* Tool grid */}
      {filtered.length === 0 ? (
        <div style={{
          padding: "30px 20px", textAlign: "center",
          background: C.bg2, border: `1px dashed ${C.b1}`, borderRadius: 10,
          color: C.t2, fontFamily: C.fontMono, fontSize: 11, letterSpacing: ".06em",
        }}>
          NO TOOLS MATCH “{query}” IN {category === "all" ? "ANY CATEGORY" : category.toUpperCase()}.
        </div>
      ) : (
        <div style={{
          display: "grid", gridTemplateColumns: "repeat(auto-fill, minmax(320px, 1fr))",
          gap: 10,
        }}>
          {filtered.map(t => (
            <ToolCard key={t.id} t={t} />
          ))}
        </div>
      )}
    </div>
  );
}

function ToolCard({ t }: { t: any }) {
  const cat = TOOL_CATEGORIES[t.category];
  const lang = LANGUAGE_META[t.language] || LANGUAGE_META.python;

  return (
    <div
      style={{
        background: C.bg2, border: `1px solid ${C.b0}`,
        borderTop: `2px solid ${cat.color}`,
        borderRadius: 10, padding: "12px 14px",
        display: "flex", flexDirection: "column", gap: 8,
        transition: "all .15s",
      }}
      onMouseEnter={e => {
        e.currentTarget.style.borderColor = C.b2;
        e.currentTarget.style.borderTopColor = cat.color;
        e.currentTarget.style.transform = "translateY(-1px)";
      }}
      onMouseLeave={e => {
        e.currentTarget.style.borderColor = C.b0;
        e.currentTarget.style.borderTopColor = cat.color;
        e.currentTarget.style.transform = "";
      }}>

      {/* Header: icon + name + language tag */}
      <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
        <div style={{
          width: 30, height: 30, borderRadius: 8,
          background: `${cat.color}22`, border: `1px solid ${cat.color}44`,
          display: "flex", alignItems: "center", justifyContent: "center",
          flexShrink: 0,
        }}>
          <FluentIcon name={t.icon} size={15} />
        </div>
        <div style={{ display: "flex", flexDirection: "column", minWidth: 0, flex: 1 }}>
          <span style={{
            fontSize: 13, fontWeight: 700, color: C.heading,
            lineHeight: 1.1, whiteSpace: "nowrap", overflow: "hidden", textOverflow: "ellipsis",
          }}>{t.name}</span>
          <span style={{
            fontFamily: C.fontMono, fontSize: 8, color: cat.color,
            letterSpacing: ".1em", textTransform: "uppercase", marginTop: 3,
          }}>{cat.label}</span>
        </div>
        <span style={{
          fontFamily: C.fontMono, fontSize: 8,
          color: lang.color,
          background: `${lang.color}18`,
          border: `1px solid ${lang.color}55`,
          padding: "2px 6px", borderRadius: 4,
          letterSpacing: ".1em", fontWeight: 600, flexShrink: 0,
        }}>{lang.label}</span>
      </div>

      {/* Description */}
      <p style={{ fontSize: 11.5, lineHeight: 1.6, color: C.t1 }}>
        {t.description}
      </p>

      {/* IO row */}
      <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 6 }}>
        <IOList label="INPUTS"  items={t.inputs}/>
        <IOList label="OUTPUTS" items={t.outputs}/>
      </div>

      {/* Footer: agents + example prompt */}
      {t.agents?.length > 0 && (
        <div style={{
          display: "flex", alignItems: "center", gap: 4, flexWrap: "wrap",
          fontFamily: C.fontMono, fontSize: 8, color: C.t3,
          letterSpacing: ".06em", borderTop: `1px solid ${C.b0}`, paddingTop: 8,
        }}>
          <span style={{ letterSpacing: ".12em", textTransform: "uppercase" }}>Used by</span>
          {t.agents.map((a: string) => (
            <span key={a} style={{
              background: C.bg3, border: `1px solid ${C.b0}`,
              padding: "1px 6px", borderRadius: 3,
              color: C.t2, textTransform: "lowercase",
            }}>{a.replace(/_/g, " ")}</span>
          ))}
        </div>
      )}

      {t.example && (
        <div style={{
          fontFamily: C.fontMono, fontSize: 10, color: C.t2,
          fontStyle: "italic", padding: "6px 9px",
          background: C.bg3,
          borderLeft: `2px solid ${cat.color}55`,
          borderRadius: "0 5px 5px 0",
        }}>“{t.example}”</div>
      )}

      {/* Backend path */}
      <div style={{
        fontFamily: C.fontMono, fontSize: 8, color: C.t3,
        letterSpacing: ".04em", wordBreak: "break-all",
      }}>{t.backend}</div>

      {/* Tool Runner */}
      <ToolRunner tool={t} catColor={cat.color} />
    </div>
  );
}

function CategoryPill({ active, color, icon, label, count, onClick }: any) {
  return (
    <button onClick={onClick}
      style={{
        display: "flex", alignItems: "center", gap: 6,
        padding: "6px 12px", borderRadius: 20,
        background: active ? `${color}22` : C.bg2,
        border: `1px solid ${active ? `${color}66` : C.b0}`,
        color: active ? color : C.t2,
        fontFamily: C.fontMono, fontSize: 10, fontWeight: active ? 600 : 400,
        letterSpacing: ".06em", cursor: "pointer", transition: "all .15s",
      }}
      onMouseEnter={e => { if (!active) e.currentTarget.style.borderColor = C.b2; }}
      onMouseLeave={e => { if (!active) e.currentTarget.style.borderColor = C.b0; }}>
      <span style={{ display: "inline-flex", alignItems: "center" }}><FluentIcon name={icon} size={11} /></span>
      <span>{label}</span>
      <span style={{ color: C.t3, fontWeight: 400 }}>{count}</span>
    </button>
  );
}

function IOList({ label, items }: any) {
  return (
    <div style={{
      background: C.bg3, border: `1px solid ${C.b0}`,
      borderRadius: 6, padding: "6px 9px",
      display: "flex", flexDirection: "column", gap: 3,
    }}>
      <span style={{
        fontFamily: C.fontMono, fontSize: 8, color: C.t3,
        letterSpacing: ".12em", textTransform: "uppercase",
      }}>{label}</span>
      <div style={{ display: "flex", gap: 3, flexWrap: "wrap" }}>
        {items.slice(0, 4).map((it: string, i: number) => (
          <span key={i} style={{
            fontFamily: C.fontMono, fontSize: 9, color: C.t1,
          }}>
            {it}{i < Math.min(items.length, 4) - 1 ? "," : ""}
          </span>
        ))}
        {items.length > 4 && (
          <span style={{ fontFamily: C.fontMono, fontSize: 9, color: C.t3 }}>
            +{items.length - 4}
          </span>
        )}
      </div>
    </div>
  );
}

function ToolRunner({ tool, catColor }: { tool: any, catColor: string }) {
  const [expanded, setExpanded] = useState(false);
  const [inputs, setInputs] = useState<Record<string, string>>({});
  const [loading, setLoading] = useState(false);
  const [output, setOutput] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const runTool = async () => {
    setLoading(true);
    setError(null);
    setOutput(null);

    // Convert string inputs to basic types for the backend
    const parsedKwargs: Record<string, any> = {};
    for (const [k, v] of Object.entries(inputs)) {
      if (!v) continue;
      // if it looks like a number, cast it
      if (!isNaN(Number(v))) {
        parsedKwargs[k] = Number(v);
      } else if (v.toLowerCase() === "true" || v.toLowerCase() === "false") {
        parsedKwargs[k] = v.toLowerCase() === "true";
      } else {
        parsedKwargs[k] = v;
      }
    }

    try {
      const res = await fetch(API + "/tools/execute", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ tool_id: tool.id, kwargs: parsedKwargs })
      });
      const data = await res.json();
      if (!res.ok) {
        setError(data.detail || data.error || "Execution failed");
      } else {
        try {
          const parsed = JSON.parse(data.output);
          setOutput(JSON.stringify(parsed, null, 2));
        } catch {
          setOutput(data.output);
        }
      }
    } catch (err: any) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  const isLongOutput = output && (output.length > 300 || output.split('\n').length > 6);
  const [showFullOutput, setShowFullOutput] = useState(false);

  if (tool.inputs.length === 0 && tool.id !== "neon_list_tools") return null;

  return (
    <div style={{ marginTop: 8, borderTop: `1px solid ${C.b0}`, paddingTop: 8 }}>
      <button 
        onClick={() => setExpanded(!expanded)}
        style={{
          background: "transparent", border: "none", color: catColor,
          fontFamily: C.fontUi, fontSize: 11, fontWeight: 600, cursor: "pointer",
          padding: 0, textDecoration: "underline", opacity: 0.8
        }}
      >
        {expanded ? "Hide Runner" : "Test Tool ►"}
      </button>

      {expanded && (
        <div style={{ marginTop: 10, display: "flex", flexDirection: "column", gap: 8 }}>
          {tool.inputs.map((inp: string) => (
            <div key={inp} style={{ display: "flex", flexDirection: "column", gap: 4 }}>
              <label style={{ fontFamily: C.fontMono, fontSize: 9, color: C.t2 }}>{inp}</label>
              <input 
                type="text" 
                value={inputs[inp] || ""}
                onChange={e => setInputs({...inputs, [inp]: e.target.value})}
                style={{
                  background: C.bg3, border: `1px solid ${C.b0}`, borderRadius: 4,
                  color: C.t0, padding: "4px 8px", fontSize: 11, fontFamily: C.fontUi,
                  outline: "none"
                }}
              />
            </div>
          ))}
          
          <button 
            onClick={runTool}
            disabled={loading}
            style={{
              background: catColor, color: "#fff", border: "none", borderRadius: 4,
              padding: "6px 12px", fontSize: 11, fontWeight: 600, cursor: loading ? "wait" : "pointer",
              alignSelf: "flex-start", marginTop: 4, opacity: loading ? 0.7 : 1
            }}
          >
            {loading ? "Running..." : "Execute"}
          </button>

          {error && (
            <div style={{ color: C.red, fontSize: 11, background: `${C.red}22`, padding: "6px 8px", borderRadius: 4, marginTop: 4 }}>
              {error}
            </div>
          )}

          {output && (
            <div style={{ display: "flex", flexDirection: "column", gap: 4, marginTop: 4 }}>
              <pre style={{
                background: C.bg1, border: `1px solid ${C.b0}`, borderRadius: 6,
                padding: "8px 10px", fontSize: 11, color: C.t1, overflowX: "auto",
                whiteSpace: "pre-wrap", overflowWrap: "anywhere", wordBreak: "normal", margin: 0,
                maxHeight: showFullOutput ? "none" : 120,
                overflow: "hidden", fontFamily: C.fontMono
              }}>
                {output}
              </pre>
              {isLongOutput && (
                <button 
                  onClick={() => setShowFullOutput(!showFullOutput)}
                  style={{
                    background: "transparent", border: "none", color: "#0066ff",
                    fontFamily: C.fontUi, fontSize: 11, fontWeight: 600, cursor: "pointer",
                    padding: 0, alignSelf: "flex-start", textDecoration: "underline"
                  }}
                >
                  {showFullOutput ? "Show less" : "Show more...."}
                </button>
              )}
            </div>
          )}
        </div>
      )}
    </div>
  );
}
