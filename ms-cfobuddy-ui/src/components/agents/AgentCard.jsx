/**
 * Renders one structured AgentCard. Switches on `kind` so the backend
 * can emit any of: kpi, cm-stack, scenarios, allocation, risks,
 * tripwires, forecast, discount-impact, growth, ops, summary.
 *
 * The card is style-coherent with the rest of Microsoft Command Center:
 *   - bg2 background, b0 border, colored top-stripe = card.accent
 *   - 9px mono uppercase title, 11–13px body
 */

const SEV_COLORS = { HIGH: "var(--red)", MED: "var(--amber)", LOW: "var(--cyan)" };
const STATUS_COLORS = {
  GREEN: "var(--cyan)", BLUE: "var(--blue3)",
  YELLOW: "var(--amber)", AMBER: "var(--amber)",
  RED: "var(--red)",
};

function Frame({ title, accent, children }) {
  return (
    <div style={{
      background: "var(--bg2)",
      border: "1px solid var(--b0)",
      borderTop: `2px solid ${accent || "var(--blue2)"}`,
      borderRadius: 8,
      padding: "10px 12px",
      display: "flex",
      flexDirection: "column",
      gap: 8,
    }}>
      <div style={{
        fontFamily: "var(--mono)", fontSize: 9, letterSpacing: ".12em",
        textTransform: "uppercase", color: "var(--t2)",
      }}>{title}</div>
      {children}
    </div>
  );
}

function KpiGrid({ items }) {
  return (
    <div style={{
      display: "grid",
      gridTemplateColumns: `repeat(${Math.min(items.length, 4)}, 1fr)`,
      gap: 6,
    }}>
      {items.map((it, i) => (
        <div key={i} style={{
          background: "var(--bg3)", border: "1px solid var(--b0)",
          borderRadius: 6, padding: "7px 9px",
          display: "flex", flexDirection: "column", gap: 2,
        }}>
          <div style={{
            fontFamily: "var(--mono)", fontSize: 8, color: "var(--t3)",
            letterSpacing: ".1em", textTransform: "uppercase",
          }}>{it.label}</div>
          <div style={{
            fontFamily: "var(--mono)", fontSize: 13, color: "var(--t0)", fontWeight: 600,
          }}>{it.value}</div>
          {it.status && (
            <div style={{
              fontFamily: "var(--mono)", fontSize: 8,
              color: STATUS_COLORS[it.status] || "var(--t3)",
            }}>● {it.status}</div>
          )}
          {it.delta && (
            <div style={{ fontFamily: "var(--mono)", fontSize: 8, color: "var(--t2)" }}>
              {it.delta}
            </div>
          )}
        </div>
      ))}
    </div>
  );
}

function CmStack({ p }) {
  const row = (label, value, indent = 0, total = false) => (
    <div style={{
      display: "flex", justifyContent: "space-between",
      paddingLeft: indent, fontFamily: "var(--mono)", fontSize: 11,
      color: total ? "var(--t0)" : "var(--t1)",
      borderTop: total ? "1px dashed var(--b1)" : "none",
      paddingTop: total ? 4 : 0,
      fontWeight: total ? 600 : 400,
    }}>
      <span>{label}</span><span>₹{value}</span>
    </div>
  );
  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 3 }}>
      {row("AOV", p.aov)}
      {row("− Discount", p.discount, 8)}
      {row("− COGS", p.cogs, 8)}
      {row("= CM1", p.cm1, 0, true)}
      {row("− Delivery", p.delivery, 8)}
      {row("− Platform Fee", p.platform, 8)}
      {row("= CM2", p.cm2, 0, true)}
      {row("− Dark-store Overhead", p.overhead, 8)}
      {row("= CM3", p.cm3, 0, true)}
    </div>
  );
}

function ScenariosTable({ p }) {
  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 4 }}>
      {p.rows.map((r, i) => (
        <div key={i} style={{
          display: "grid",
          gridTemplateColumns: "1.2fr .8fr .8fr 1fr 2fr",
          gap: 6, padding: "6px 8px",
          background: r.meets_target ? "rgba(0,224,184,.05)" : "var(--bg3)",
          border: `1px solid ${r.meets_target ? "rgba(0,224,184,.3)" : "var(--b0)"}`,
          borderRadius: 6,
          fontFamily: "var(--mono)", fontSize: 10, color: "var(--t1)",
        }}>
          <span style={{ color: "var(--t0)", fontWeight: 600 }}>{r.label}</span>
          <span>Burn {r.burn}</span>
          <span>Runway {r.runway_mo}</span>
          <span>End ₹ {r.end_cash}</span>
          <span style={{ color: "var(--t2)" }}>{r.note}</span>
        </div>
      ))}
      {p.burn_ceiling_for_target && (
        <div style={{
          fontFamily: "var(--mono)", fontSize: 9, color: "var(--t3)",
          letterSpacing: ".08em", marginTop: 4,
        }}>
          burn ceiling for {p.target} mo target: <span style={{ color: "var(--cyan)" }}>{p.burn_ceiling_for_target}</span>
        </div>
      )}
    </div>
  );
}

function AllocationTable({ p }) {
  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 4 }}>
      {p.rows.map((r, i) => (
        <div key={i} style={{
          display: "grid",
          gridTemplateColumns: "1fr .8fr .8fr 1fr 2fr",
          gap: 6, padding: "6px 8px",
          background: "var(--bg3)", border: "1px solid var(--b0)",
          borderRadius: 6, fontFamily: "var(--mono)", fontSize: 10, color: "var(--t1)",
        }}>
          <span style={{ color: "var(--t0)", fontWeight: 600, textTransform: "uppercase" }}>
            {r.category}
          </span>
          <span>{r.current_pct}% →</span>
          <span style={{ color: r.delta_pct >= 0 ? "var(--cyan)" : "var(--amber)" }}>
            {r.proposed_pct}%
          </span>
          <span>₹{Math.round(r.amount).toLocaleString("en-IN")}</span>
          <span style={{ color: "var(--t2)" }}>{r.reason}</span>
        </div>
      ))}
    </div>
  );
}

function RiskList({ p }) {
  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 5 }}>
      {p.items.map((r, i) => (
        <div key={i} style={{
          padding: "7px 9px", borderRadius: 6,
          background: "var(--bg3)",
          border: `1px solid ${SEV_COLORS[r.severity] || "var(--b0)"}66`,
          display: "flex", flexDirection: "column", gap: 3,
        }}>
          <div style={{ display: "flex", alignItems: "center", gap: 6 }}>
            <span style={{
              fontFamily: "var(--mono)", fontSize: 9, padding: "1px 5px",
              borderRadius: 3, color: "#fff",
              background: SEV_COLORS[r.severity] || "var(--t3)",
            }}>{r.severity}</span>
            <span style={{ fontFamily: "var(--mono)", fontSize: 12, color: "var(--t0)", fontWeight: 600 }}>
              {r.name}
            </span>
            <span style={{ marginLeft: "auto", fontFamily: "var(--mono)", fontSize: 9, color: "var(--t3)" }}>
              {r.likelihood}
            </span>
          </div>
          <div style={{ fontFamily: "var(--mono)", fontSize: 10, color: "var(--t1)" }}>
            {r.impact}
          </div>
          <div style={{ fontFamily: "var(--mono)", fontSize: 10, color: "var(--cyan)" }}>
            ↳ {r.mitigation}
          </div>
        </div>
      ))}
    </div>
  );
}

function TripwireList({ p }) {
  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 4 }}>
      {p.items.map((t, i) => (
        <div key={i} style={{
          padding: "6px 9px", borderRadius: 5,
          background: t.fired ? "rgba(255,61,90,.08)" : "var(--bg3)",
          border: `1px solid ${t.fired ? "var(--red)" : "var(--b0)"}`,
          fontFamily: "var(--mono)", fontSize: 10, color: "var(--t1)",
          display: "flex", flexDirection: "column", gap: 2,
        }}>
          <div style={{ color: t.fired ? "var(--red)" : "var(--t0)" }}>
            {t.fired ? "🔴" : "○"} {t.condition}
          </div>
          <div style={{ color: "var(--t2)", paddingLeft: 14 }}>↳ {t.action}</div>
        </div>
      ))}
    </div>
  );
}

function ForecastChart({ p }) {
  if (!p.points?.length) return null;
  const all = p.points.flatMap(pt => [pt.optimistic, pt.base, pt.pessimistic]);
  const max = Math.max(...all, 0);
  const min = Math.min(...all, 0);
  const range = max - min || 1;
  const h = 70;
  const yFor = v => h - ((v - min) / range) * h;
  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 6 }}>
      <svg viewBox={`0 0 220 ${h + 12}`} style={{ width: "100%", height: h + 12 }}>
        <line x1="0" y1={yFor(0)} x2="220" y2={yFor(0)} stroke="var(--b1)" strokeDasharray="2 3"/>
        {["optimistic", "base", "pessimistic"].map((k, idx) => {
          const stroke = ["#00e0b8", "#5aa8ff", "#ff3d5a"][idx];
          const d = p.points.map((pt, i) => `${i === 0 ? "M" : "L"} ${(i * 220) / (p.points.length - 1 || 1)} ${yFor(pt[k])}`).join(" ");
          return <path key={k} d={d} stroke={stroke} strokeWidth="2" fill="none"/>;
        })}
      </svg>
      <div style={{ display: "grid", gridTemplateColumns: "repeat(3,1fr)", gap: 4 }}>
        {p.points.map((pt, i) => (
          <div key={i} style={{
            background: "var(--bg3)", border: "1px solid var(--b0)", borderRadius: 5,
            padding: "5px 7px", fontFamily: "var(--mono)", fontSize: 9, color: "var(--t2)",
          }}>
            <div style={{ color: "var(--t0)", fontWeight: 600 }}>DAY {pt.day}</div>
            <div style={{ color: "var(--cyan)" }}>OPT {Math.round(pt.optimistic / 1000)}k</div>
            <div style={{ color: "var(--blue3)" }}>BASE {Math.round(pt.base / 1000)}k</div>
            <div style={{ color: "var(--red)" }}>PESS {Math.round(pt.pessimistic / 1000)}k</div>
          </div>
        ))}
      </div>
    </div>
  );
}

function DiscountImpact({ p }) {
  const safe = p.viable === p.total;
  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 6 }}>
      <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr 1fr", gap: 6 }}>
        {[
          { label: "VIABLE", value: `${p.viable}/${p.total}`, color: "var(--cyan)" },
          { label: "BURNS", value: p.not_viable, color: "var(--red)" },
          { label: "AVG NEW CM2", value: `₹${p.avg_new_cm2}`, color: "var(--blue3)" },
        ].map((it, i) => (
          <div key={i} style={{
            background: "var(--bg3)", border: "1px solid var(--b0)",
            borderRadius: 5, padding: "6px 8px",
          }}>
            <div style={{ fontFamily: "var(--mono)", fontSize: 8, color: "var(--t3)" }}>{it.label}</div>
            <div style={{ fontFamily: "var(--mono)", fontSize: 13, color: it.color, fontWeight: 600 }}>
              {it.value}
            </div>
          </div>
        ))}
      </div>
      <div style={{
        fontFamily: "var(--mono)", fontSize: 10,
        color: safe ? "var(--cyan)" : "var(--amber)",
      }}>
        {p.recommendation}
      </div>
    </div>
  );
}

function GrowthCard({ p }) {
  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 6 }}>
      <div style={{ display: "grid", gridTemplateColumns: "repeat(4,1fr)", gap: 6 }}>
        {[
          { label: "CAC",     value: `₹${p.cac}` },
          { label: "LTV",     value: `₹${p.ltv}` },
          { label: "LTV:CAC", value: `${p.ratio}x` },
          { label: "PAYBACK", value: `${p.payback_mo} mo` },
        ].map((it, i) => (
          <div key={i} style={{
            background: "var(--bg3)", border: "1px solid var(--b0)",
            borderRadius: 5, padding: "6px 8px",
          }}>
            <div style={{ fontFamily: "var(--mono)", fontSize: 8, color: "var(--t3)" }}>{it.label}</div>
            <div style={{ fontFamily: "var(--mono)", fontSize: 13, color: "var(--t0)", fontWeight: 600 }}>
              {it.value}
            </div>
          </div>
        ))}
      </div>
      {p.formula && (
        <div style={{ fontFamily: "var(--mono)", fontSize: 9, color: "var(--t3)" }}>
          {p.formula}
        </div>
      )}
      {p.ratio_health && (
        <div style={{ fontFamily: "var(--mono)", fontSize: 10, color: "var(--t1)" }}>
          {p.ratio_health}
        </div>
      )}
    </div>
  );
}

function OpsCard({ p }) {
  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 6 }}>
      <div style={{ fontFamily: "var(--mono)", fontSize: 11,
                    color: STATUS_COLORS[p.status] || "var(--t1)" }}>
        ● {p.label}  ·  avg delay {p.avg_delay} min  ·  cost ₹{p.avg_cost}/order
      </div>
      {p.zones?.length > 0 && (
        <div style={{ display: "flex", flexDirection: "column", gap: 3 }}>
          {p.zones.map((z, i) => (
            <div key={i} style={{
              display: "flex", justifyContent: "space-between",
              padding: "4px 8px", background: "var(--bg3)",
              border: "1px solid var(--b0)", borderRadius: 4,
              fontFamily: "var(--mono)", fontSize: 10, color: "var(--t1)",
            }}>
              <span>{z.zone}</span>
              <span style={{ color: STATUS_COLORS[z.congestion] || "var(--t2)" }}>
                {z.congestion}
              </span>
              <span>{z.packing_delay_minutes} min</span>
              <span>q {z.queue_depth}</span>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

function SummaryList({ p }) {
  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 3 }}>
      {p.lines.map((l, i) => (
        <div key={i} style={{ fontFamily: "var(--mono)", fontSize: 11, color: "var(--t1)" }}>
          • {l}
        </div>
      ))}
    </div>
  );
}

const KIND_TO_BODY = {
  "kpi":             KpiGrid,
  "cm-stack":        CmStack,
  "scenarios":       ScenariosTable,
  "allocation":      AllocationTable,
  "risks":           RiskList,
  "tripwires":       TripwireList,
  "forecast":        ForecastChart,
  "discount-impact": DiscountImpact,
  "growth":          GrowthCard,
  "ops":             OpsCard,
  "summary":         SummaryList,
};

export default function AgentCard({ card }) {
  const Body = KIND_TO_BODY[card.kind];
  if (!Body) {
    return (
      <Frame title={card.title} accent={card.accent}>
        <pre style={{
          fontFamily: "var(--mono)", fontSize: 10, color: "var(--t2)",
          whiteSpace: "pre-wrap", margin: 0,
        }}>
          {JSON.stringify(card.payload, null, 2)}
        </pre>
      </Frame>
    );
  }
  // KpiGrid wants `items`, but the payload has `{items: [...]}`. Pass payload.items where appropriate.
  const props = card.kind === "kpi" ? { items: card.payload.items || [] } : { p: card.payload };
  return (
    <Frame title={card.title} accent={card.accent}>
      <Body {...props} />
    </Frame>
  );
}
