import TermHelp from "./TermHelp";

const COLOR = { green:"#00d87a", yellow:"#ffb020", red:"#ff3d5a" };

function KpiCard({ label, value, sub, health }) {
  return (
    <div style={{
      background:"var(--bg2)", border:`1px solid ${COLOR[health]}33`,
      borderTop:`2px solid ${COLOR[health]}`,
      borderRadius:10, padding:"14px 16px",
    }}>
      <TermHelp
        label={label.toUpperCase()}
        iconColor={COLOR[health]}
        style={{ fontSize:10, color:"var(--t2)", letterSpacing:".1em", marginBottom:6, textTransform:"uppercase" }}
      />
      <div style={{ fontFamily:"monospace", fontSize:22, color:"var(--t0)", fontWeight:600 }}>
        {value}
      </div>
      <div style={{ fontSize:10, color: COLOR[health], marginTop:4 }}>{sub}</div>
    </div>
  );
}

export default function MetricsGrid({ metrics }) {
  const { ltv, ltvCacRatio, payback, breakEvenMonth, health } = metrics;

  return (
    <div style={{ display:"grid", gridTemplateColumns:"1fr 1fr", gap:10 }}>
      <KpiCard
        label="LTV"
        value={`₹${ltv.toFixed(0)}`}
        sub={health.ltv === "green" ? "Healthy" : health.ltv === "yellow" ? "Watch" : "Too Low"}
        health={health.ltv}
      />
      <KpiCard
        label="LTV : CAC"
        value={ltvCacRatio.toFixed(2) + "x"}
        sub={ltvCacRatio >= 3 ? "≥ 3x benchmark ✓" : ltvCacRatio >= 1 ? "Below 3x target" : "Danger zone"}
        health={health.ratio}
      />
      <KpiCard
        label="Payback Period"
        value={payback.toFixed(1) + " mo"}
        sub={payback <= 12 ? "Under 12mo ✓" : payback <= 18 ? "Acceptable" : "Too long"}
        health={health.payback}
      />
      <KpiCard
        label="Break-even Month"
        value={breakEvenMonth > 0 ? `M${breakEvenMonth}` : "Never"}
        sub={breakEvenMonth > 0 ? `CAC recovered at month ${breakEvenMonth}` : "Reduce churn or CAC"}
        health={breakEvenMonth > 0 && breakEvenMonth <= 12 ? "green" : breakEvenMonth <= 18 ? "yellow" : "red"}
      />
    </div>
  );
}
