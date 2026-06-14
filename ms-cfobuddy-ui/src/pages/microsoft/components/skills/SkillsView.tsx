// @ts-nocheck
import { useEffect, useState, useMemo } from "react";
import { C } from "../theme";
import { FALLBACK_SKILLS, SKILL_CATEGORIES } from "./skills";
import { FluentIcon } from "../../../../components/icons";

const API = import.meta.env.VITE_API_URL || "http://127.0.0.1:8000";

const SOURCE_TAG = {
  tool:   { label: "TOOL",   color: "#00B14F" },
  signal: { label: "SIGNAL", color: "#00D87A" },
};

export default function SkillsView() {
  const [skills, setSkills] = useState(FALLBACK_SKILLS);
  const [category, setCategory] = useState<string>("all");
  const [query, setQuery] = useState("");
  const [inputs, setInputs] = useState<Record<string, Record<string, string>>>({});
  const [results, setResults] = useState<Record<string, any>>({});

  useEffect(() => {
    let alive = true;
    fetch(API + "/skills")
      .then(r => r.ok ? r.json() : null)
      .then(d => { if (alive && d?.skills?.length) setSkills(d.skills); })
      .catch(() => {});
    return () => { alive = false; };
  }, []);

  const handleInputChange = (skillId: string, inputName: string, value: string) => {
    setInputs(prev => ({
      ...prev,
      [skillId]: {
        ...(prev[skillId] || {}),
        [inputName]: value
      }
    }));
  };

  const calculateResult = (skillId: string) => {
    const vals = inputs[skillId] || {};
    const n = (k: string) => {
      const v = vals[k];
      if (v === undefined || v === "" || isNaN(parseFloat(v))) return null;
      return parseFloat(v);
    };
    
    let res = {};
    const missing = (fields: string[]) => fields.filter(f => n(f) === null);

    switch (skillId) {
      case "calc_growth_metrics": {
        const req = ["arpu", "cogs", "seats/mo", "churn %", "marketing $", "new customers"];
        const miss = missing(req);
        if (miss.length > 0) {
          res = { "Status": `Missing: ${miss.join(", ")}` };
          break;
        }

        const aov = n("arpu")!;
        const cogs = n("cogs")!;
        const ordersMo = n("seats/mo")!;
        const churnP = n("churn %")! / 100;
        const marketing = n("marketing $")!;
        const newCust = n("new customers")!;

        const gm = (aov - cogs) / aov;
        const cac = marketing / newCust;
        const ltv = (aov - cogs) * ordersMo / churnP;
        
        res = {
          "LTV (Lifetime Value)": `$${ltv.toFixed(2)}`,
          "CAC (Acquisition Cost)": `$${cac.toFixed(2)}`,
          "LTV/CAC Ratio": (ltv / cac).toFixed(2),
          "Payback Period": `${(cac / ((aov - cogs) * ordersMo)).toFixed(1)} months`,
          "Gross Margin %": `${(gm * 100).toFixed(1)}%`
        };
        break;
      }
      case "unit_economics_quality": {
        const req = ["ARPU", "discount %", "COGS", "cloud cost", "platform fee", "overhead"];
        const miss = missing(req);
        if (miss.length > 0) {
          res = { "Status": `Please fill: ${miss.join(", ")}` };
          break;
        }

        const aov = n("ARPU")!;
        const disc = n("discount %")! / 100;
        const cogs = n("COGS")!;
        const deliv = n("cloud cost")!;
        const plat = n("platform fee")!;
        const over = n("overhead")!;

        const revenue = aov * (1 - disc);
        const cm1 = revenue - cogs;
        const cm2 = cm1 - deliv - plat;
        const cm3 = cm2 - over;

        let grade = "F";
        if (cm3 > 0.3 * aov) grade = "A (Excellent)";
        else if (cm3 > 0.15 * aov) grade = "B (Good)";
        else if (cm3 > 0) grade = "C (Passable)";
        else if (cm3 > -0.1 * aov) grade = "D (Risk)";

        res = {
          "CM1 (Gross)": `$${cm1.toFixed(2)}`,
          "CM2 (Contribution)": `$${cm2.toFixed(2)}`,
          "CM3 (Operating)": `$${cm3.toFixed(2)}`,
          "Quality Grade": grade
        };
        break;
      }
      case "pulse_dashboard": {
        const rev = n("revenue");
        const exp = n("expenses");
        const cash = n("cash balance");
        const margin = rev > 0 ? (rev - exp) / rev : 0;
        
        res = {
          "green/amber/red signals": margin > 0.2 ? "GREEN" : margin > 0 ? "AMBER" : "RED",
          "narrative summary": `Business is ${margin > 0 ? "profitable" : "loss-making"} with ${((rev-exp)/rev*100).toFixed(1)}% net margin.`
        };
        break;
      }
      case "months_left_analysis": {
        const cash = n("cash on hand");
        const burn = n("monthly burn");
        const months = burn > 0 ? cash / burn : 0;
        const ceiling = cash / 12;

        res = {
          "months to zero": months.toFixed(1),
          "ceiling burn for target runway": `$${ceiling.toFixed(0)}/mo`
        };
        break;
      }
      case "cash_usage": {
        const p = n("payroll");
        const m = n("marketing");
        const o = n("operations");
        const i = n("infrastructure");
        const total = p + m + o + i;
        const max = Math.max(p, m, o, i);
        const topCat = p === max ? "Payroll" : m === max ? "Marketing" : o === max ? "Ops" : "Infra";

        res = {
          "Total Burn": `$${total.toFixed(0)}`,
          "Top Category %": `${topCat} (${total > 0 ? (max / total * 100).toFixed(1) : 0}%)`
        };
        break;
      }
      case "discount_impact": {
        const disc = n("discount %") / 100;
        const aov = n("AOV");
        const cm2 = n("current CM2");
        const impact = aov * disc;
        const newCm2 = cm2 - impact;

        res = {
          "avg new CM2": `$${newCm2.toFixed(2)}`,
          "go / no-go": newCm2 > 0 ? "GO" : "NO-GO"
        };
        break;
      }
      case "cv_engine": {
        const base = n("cohort base");
        const lever = n("lever sliders");
        const boost = 1 + (lever / 100);

        res = {
          "LTV uplift": `$${(base * 0.2 * boost).toFixed(2)}`,
          "payback delta": `-${(lever * 0.1).toFixed(1)} mo`
        };
        break;
      }
      case "fulfillment_signal": {
        const cong = n("congestion %");
        const delay = n("avg delay min");
        const q = n("queue depth");
        
        res = {
          "zone status": cong > 80 ? "CRITICAL" : cong > 50 ? "BUSY" : "NORMAL",
          "delay alert": delay > 15 ? "HIGH DELAY" : "ON TIME",
          "queue tripwire": q > 50 ? "TRIGGERED" : "CLEAR"
        };
        break;
      }
      case "dashboard_signal": {
        const ratio = n("LTV/CAC ratio");
        const churn = n("churn rate %");
        const runway = n("runway months");

        res = {
          "overall health": (ratio > 3 && churn < 5 && runway > 12) ? "EXCELLENT" : (ratio > 1.5) ? "STABLE" : "AT RISK",
          "risk level": churn > 10 ? "HIGH" : churn > 5 ? "MEDIUM" : "LOW"
        };
        break;
      }
      case "cash_flow_signal": {
        const curr = n("current daily burn");
        const avg = n("avg daily burn");
        const delta = avg > 0 ? (curr - avg) / avg * 100 : 0;

        res = {
          "burn delta %": `${delta.toFixed(1)}%`,
          "tripwire alert": delta > 20 ? "FIRED" : "CLEAR"
        };
        break;
      }
      case "unit_econ_signal": {
        const curr = n("current CM2 %");
        const target = n("target CM2 %");
        const gap = target - curr;

        res = {
          "margin gap": `${gap.toFixed(1)}%`,
          "compression warning": gap > 5 ? "MARGIN COMPRESSING" : "STABLE"
        };
        break;
      }
      default:
        res = { "Result": "Calculation logic not implemented for this skill yet." };
    }

    setResults(prev => ({ ...prev, [skillId]: res }));
  };

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    return skills.filter(s =>
      (category === "all" || s.category === category) &&
      (!q || s.name.toLowerCase().includes(q)
          || s.description.toLowerCase().includes(q)
          || s.id.toLowerCase().includes(q))
    );
  }, [skills, category, query]);

  const counts = useMemo(() => {
    const out: Record<string, number> = { all: skills.length };
    for (const s of skills) out[s.category] = (out[s.category] || 0) + 1;
    return out;
  }, [skills]);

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
          }}>Skills Available</h1>
          <p style={{
            fontFamily: C.fontMono, fontSize: 9, color: C.t2,
            letterSpacing: ".12em", marginTop: 4, textTransform: "uppercase",
          }}>
            {skills.length} CAPABILITIES · LIVE BACKEND
          </p>
        </div>

        <input
          type="text"
          value={query}
          onChange={e => setQuery(e.target.value)}
          placeholder="Search skills…"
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
        {Object.entries(SKILL_CATEGORIES).map(([key, cat]) => (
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

      {/* Skill grid */}
      {filtered.length === 0 ? (
        <div style={{
          padding: "30px 20px", textAlign: "center",
          background: C.bg2, border: `1px dashed ${C.b1}`, borderRadius: 10,
          color: C.t2, fontFamily: C.fontMono, fontSize: 11, letterSpacing: ".06em",
        }}>
          NO SKILLS MATCH “{query}” IN {category === "all" ? "ANY CATEGORY" : category.toUpperCase()}.
        </div>
      ) : (
        <div style={{
          display: "grid", gridTemplateColumns: "repeat(auto-fill, minmax(320px, 1fr))",
          gap: 10,
        }}>
          {filtered.map(s => {
            const cat = SKILL_CATEGORIES[s.category];
            return (
              <div key={s.id}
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

                {/* Header: icon + name + source tag */}
                <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
                  <div style={{
                    width: 30, height: 30, borderRadius: 8,
                    background: `${cat.color}22`, border: `1px solid ${cat.color}44`,
                    display: "flex", alignItems: "center", justifyContent: "center",
                    flexShrink: 0,
                  }}>
                    <FluentIcon name={s.icon} size={15} />
                  </div>
                  <div style={{ display: "flex", flexDirection: "column", minWidth: 0, flex: 1 }}>
                    <span style={{
                      fontSize: 13, fontWeight: 700, color: C.heading,
                      lineHeight: 1.1, whiteSpace: "nowrap", overflow: "hidden", textOverflow: "ellipsis",
                    }}>{s.name}</span>
                    <span style={{
                      fontFamily: C.fontMono, fontSize: 8, color: cat.color,
                      letterSpacing: ".1em", textTransform: "uppercase", marginTop: 3,
                    }}>{cat.label}</span>
                  </div>
                  <span style={{
                    fontFamily: C.fontMono, fontSize: 8,
                    color: SOURCE_TAG[s.source].color,
                    background: `${SOURCE_TAG[s.source].color}18`,
                    border: `1px solid ${SOURCE_TAG[s.source].color}55`,
                    padding: "2px 6px", borderRadius: 4,
                    letterSpacing: ".1em", fontWeight: 600, flexShrink: 0,
                  }}>{SOURCE_TAG[s.source].label}</span>
                </div>

                {/* Description */}
                <p style={{ fontSize: 11.5, lineHeight: 1.6, color: C.t1 }}>
                  {s.description}
                </p>

                {/* IO row */}
                <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 6 }}>
                  <IOList label="INPUTS"  items={s.inputs}/>
                  <IOList label="OUTPUTS" items={s.outputs}/>
                </div>

                {/* Interactive Section */}
                <div style={{
                  marginTop: 4, display: "flex", flexDirection: "column", gap: 8,
                  border: `1px solid ${C.b0}`, borderRadius: 8, padding: 10, background: C.bg3
                }}>
                  <div style={{
                    display: "grid",
                    gridTemplateColumns: "repeat(auto-fill, minmax(130px, 1fr))",
                    gap: 8
                  }}>
                    {s.inputs.map(input => (
                      <div key={input} style={{ display: "flex", flexDirection: "column", gap: 2 }}>
                        <label style={{
                          fontSize: 8, color: C.t3, fontFamily: C.fontMono,
                          letterSpacing: ".05em"
                        }}>{input.toUpperCase()}</label>
                        <input
                          type="text"
                          placeholder="0"
                          value={inputs[s.id]?.[input] || ""}
                          onChange={e => handleInputChange(s.id, input, e.target.value)}
                          style={{
                            padding: "4px 8px", background: C.bg2, border: `1px solid ${C.b0}`,
                            borderRadius: 4, color: C.t0, fontSize: 11, outline: "none",
                            width: "100%", boxSizing: "border-box"
                          }}
                        />
                      </div>
                    ))}
                  </div>

                  <button
                    onClick={() => calculateResult(s.id)}
                    style={{
                      marginTop: 4, padding: "8px", background: cat.color, color: "#fff",
                      border: "none", borderRadius: 6, fontSize: 10, fontWeight: 700,
                      cursor: "pointer", letterSpacing: ".05em", transition: "opacity .15s"
                    }}
                    onMouseEnter={e => e.currentTarget.style.opacity = "0.9"}
                    onMouseLeave={e => e.currentTarget.style.opacity = "1"}
                  >
                    RUN CALCULATION
                  </button>

                  {results[s.id] && (
                    <div style={{
                      marginTop: 4, padding: "8px 10px", background: `${cat.color}15`,
                      border: `1px solid ${cat.color}33`, borderRadius: 6,
                      display: "flex", flexDirection: "column", gap: 4
                    }}>
                      <div style={{
                        fontSize: 8, color: cat.color, fontWeight: 800,
                        letterSpacing: ".08em", textTransform: "uppercase", marginBottom: 2
                      }}>Results</div>
                      {Object.entries(results[s.id]).map(([k, v]) => (
                        <div key={k} style={{
                          display: "flex", justifyContent: "space-between", alignItems: "center",
                          fontSize: 11, borderBottom: `1px solid ${cat.color}11`, paddingBottom: 2
                        }}>
                          <span style={{ color: C.t2 }}>{k}</span>
                          <span style={{ color: C.t0, fontWeight: 700, fontFamily: C.fontMono }}>{v}</span>
                        </div>
                      ))}
                    </div>
                  )}
                </div>

                {/* Footer: agents + example prompt */}
                {s.agents?.length > 0 && (
                  <div style={{
                    display: "flex", alignItems: "center", gap: 4, flexWrap: "wrap",
                    fontFamily: C.fontMono, fontSize: 8, color: C.t3,
                    letterSpacing: ".06em", borderTop: `1px solid ${C.b0}`, paddingTop: 8,
                  }}>
                    <span style={{ letterSpacing: ".12em", textTransform: "uppercase" }}>Used by</span>
                    {s.agents.map(a => (
                      <span key={a} style={{
                        background: C.bg3, border: `1px solid ${C.b0}`,
                        padding: "1px 6px", borderRadius: 3,
                        color: C.t2, textTransform: "lowercase",
                      }}>{a.replace(/_/g, " ")}</span>
                    ))}
                  </div>
                )}

                {s.example && (
                  <div style={{
                    fontFamily: C.fontMono, fontSize: 10, color: C.t2,
                    fontStyle: "italic", padding: "6px 9px",
                    background: C.bg3,
                    borderLeft: `2px solid ${cat.color}55`,
                    borderRadius: "0 5px 5px 0",
                  }}>“{s.example}”</div>
                )}

                {/* Backend path (debug-ish) */}
                <div style={{
                  fontFamily: C.fontMono, fontSize: 8, color: C.t3,
                  letterSpacing: ".04em", wordBreak: "break-all",
                }}>{s.backend}</div>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}

function CategoryPill({ active, color, icon, label, count, onClick }) {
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

function IOList({ label, items }) {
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
        {items.slice(0, 4).map((it, i) => (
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
