import { useState } from "react";
import { computeMetrics } from "./utils/metrics_compute";
import SliderPanel    from "./SliderPanel";
import MetricsGrid    from "./MetricsGrid";
import BreakEvenChart from "./BreakEvenChart";
import TermHelp       from "./TermHelp";
import SimChatbot     from "./SimChatbot";

const DEFAULTS = { cac:420, arpu:320, churn:3.1, margin:68 };

const GUIDE_STEPS = [
  "Move one slider at a time to isolate the impact.",
  "Compare LTV:CAC, payback, and break-even after each change.",
  "Use Ask Agent when a scenario improves one metric but weakens another.",
];

const TRACKING_POINTS = [
  "LTV:CAC target: 3x or higher",
  "Payback target: under 12 months",
  "Break-even month: earlier is healthier",
  "Churn and CAC are the biggest downside risks",
];

export default function UnitEconomics({ onSendToChat }) {
  const [inputs, setInputs]       = useState(DEFAULTS);
  const metrics = computeMetrics(inputs);
  const handleChange = (key, val) => setInputs(prev => ({ ...prev, [key]: val }));

  return (
    <div style={{
      display:"flex", flexDirection:"column", overflowY:"auto", height: "100%",
      padding:"22px", gap:16, position:"relative", zIndex:1,
      color:"var(--t0)", fontFamily:"var(--sans)",
    }}>
      {/* Header */}
      <div>
        <h1 style={{ fontSize:18, fontWeight:700, color:"#00B14F", letterSpacing:"-.02em" }}>
          Financial Simulation
        </h1>
        <p style={{ fontFamily:"var(--mono)", fontSize:9, color:"var(--t3)", letterSpacing:".1em", marginTop:2 }}>
          MICROSOFT · MOVE SLIDERS TO SEE REAL-TIME IMPACT
        </p>
      </div>

      <div style={{ marginBottom: 4 }}>
        <SimChatbot values={inputs} metrics={metrics} onChange={handleChange} />
      </div>

      <div style={{
        background:"var(--bg2)",
        border:"1px solid var(--b0)",
        borderLeft:"3px solid #00B14F",
        borderRadius:8,
        padding:"10px 14px",
        display:"grid",
        gridTemplateColumns:"1fr 1fr",
        gap:12,
      }}>
        <div>
          <div style={{
            fontFamily:"var(--mono)", fontSize:9, color:"#00B14F",
            letterSpacing:".1em", textTransform:"uppercase", marginBottom:8,
          }}>
            How to use this tool
          </div>
          <div style={{ display:"flex", flexDirection:"column", gap:4 }}>
            {GUIDE_STEPS.map((step, idx) => (
              <div key={step} style={{ display:"flex", gap:6, alignItems:"flex-start" }}>
                <span style={{
                  width:14, height:14, borderRadius:4,
                  background:"rgba(0,177,79,.12)",
                  border:"1px solid rgba(0,177,79,.35)",
                  color:"#00D87A", fontFamily:"var(--mono)", fontSize:9,
                  display:"inline-flex", alignItems:"center", justifyContent:"center",
                  flexShrink:0,
                }}>{idx + 1}</span>
                <span style={{ fontSize:11, color:"var(--t1)", lineHeight:1.35 }}>{step}</span>
              </div>
            ))}
          </div>
        </div>

        <div>
          <div style={{
            fontFamily:"var(--mono)", fontSize:9, color:"var(--t2)",
            letterSpacing:".1em", textTransform:"uppercase", marginBottom:8,
          }}>
            Points to track
          </div>
          <div style={{ display:"grid", gridTemplateColumns:"1fr 1fr", gap:"4px 8px" }}>
            {TRACKING_POINTS.map(point => (
              <div key={point} style={{
                display:"flex", alignItems:"flex-start", gap:5,
                fontSize:11, color:"var(--t1)", lineHeight:1.3,
              }}>
                <span style={{
                  width:5, height:5, borderRadius:"50%",
                  background:"#00B14F", marginTop:4, flexShrink:0,
                }}/>
                <span>{point}</span>
              </div>
            ))}
          </div>
        </div>
      </div>

      {/* Main grid — KPIs/chart left, sliders right */}
      <div style={{ display:"grid", gridTemplateColumns:"1fr 280px", gap:16 }}>
        {/* LEFT */}
        <div style={{ display:"flex", flexDirection:"column", gap:12 }}>
          <MetricsGrid metrics={metrics}/>
          <BreakEvenChart projection={metrics.projection} breakEvenMonth={metrics.breakEvenMonth}/>
        </div>

        {/* RIGHT — sliders + agent button */}
        <div style={{ display:"flex", flexDirection:"column", gap:12 }}>
          <div style={{ background:"var(--bg2)", border:"1px solid var(--b0)",
            borderRadius:10, padding:"18px" }}>
            <SliderPanel values={inputs} onChange={handleChange}/>
          </div>

          <button
            onClick={() => {
              if (onSendToChat) {
                // growth_analyst is the right agent for slider values — it produces
                // the GROWTH METRICS card + PAYBACK CURVE + RETENTION CURVE charts.
                // We format the prompt so the agent's regex parser reads OUR values
                // directly, bypassing the sample_data.json defaults.
                const arpu   = inputs.arpu;
                const churn  = inputs.churn;
                const margin = inputs.margin;
                const cac    = inputs.cac;

                // growth_metrics tool expects: aov, cogs, avg_orders_per_month,
                // monthly_churn_pct, total_marketing_spend, new_customers_acquired.
                // We map slider values: ARPU → aov, margin → derive cogs, churn → churn.
                const aov      = arpu;
                const cogsVal  = Math.round(arpu * (1 - margin / 100));
                // Estimate marketing spend and customers from CAC (CAC = spend/customers)
                const customers = 1000;   // baseline
                const spend     = Math.round(cac * customers);

                const prompt =
                  `Run a growth analysis using my simulation values:\n` +
                  `AOV ${aov}, COGS ${cogsVal}, churn ${churn}%, ` +
                  `spend ${spend}, ${customers} customers, 3.4 seats.\n\n` +
                  `My slider CAC is ₹${cac}, ARPU is ₹${arpu}/mo, Gross Margin is ${margin}%, ` +
                  `Monthly Churn is ${churn}%. ` +
                  `Please show the payback curve and retention curve for these exact inputs.`;

                onSendToChat(prompt, { autoType: true, autoSend: true, agents: ["growth_analyst"] });
              }
            }}
            style={{
              width:"100%", padding:"11px", background:"#1a6ee8",
              border:"none", borderRadius:8, color:"#fff", fontSize:12,
              fontFamily:"monospace", cursor:"pointer", letterSpacing:".06em",
              boxShadow:"0 0 18px rgba(26,110,232,0.28)",
            }}
            onMouseEnter={e => e.currentTarget.style.background="#2d88ff"}
            onMouseLeave={e => e.currentTarget.style.background="#1a6ee8"}>
            ⟶ ASK AGENT
          </button>
        </div>
      </div>
    </div>
  );
}
