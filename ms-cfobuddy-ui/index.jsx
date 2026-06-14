import { useState, useEffect, useRef, useCallback } from "react";
import {
  LineChart, Line, BarChart, Bar,
  XAxis, YAxis, Tooltip, ResponsiveContainer, Legend
} from "recharts";

const API = "http://127.0.0.1:8000";

const css = `
  @import url('https://fonts.googleapis.com/css2?family=IBM+Plex+Mono:ital,wght@0,300;0,400;0,500;1,300&family=Outfit:wght@400;500;600;700&display=swap');

  *, *::before, *::after { box-sizing: border-box; margin: 0; padding: 0; }

  :root {
    --bg0:#020b14; --bg1:#050f1e; --bg2:#081628; --bg3:#0b1e36; --bg4:#0f2848;
    --b0:#0d2240; --b1:#133060; --b2:#1a4080; --b3:#2155a8;
    --blue:#1a6ee8; --blue2:#2d88ff; --blue3:#5aa8ff;
    --cyan:#00e0b8; --cyan2:#00ffda;
    --red:#ff3d5a; --amber:#ffb020; --green:#00d87a;
    --t0:#cce4ff; --t1:#7aaad4; --t2:#3a6490; --t3:#1a3860;
    --mono:'IBM Plex Mono',monospace;
    --sans:'Outfit',sans-serif;
  }

  html, body, #root {
    height: 100%; overflow: hidden;
    background: var(--bg0); color: var(--t0);
    font-family: var(--sans);
  }

  body::before {
    content:''; position:fixed; inset:0; pointer-events:none; z-index:0;
    background-image:
      linear-gradient(rgba(26,110,232,.04) 1px, transparent 1px),
      linear-gradient(90deg, rgba(26,110,232,.04) 1px, transparent 1px);
    background-size:40px 40px;
  }

  body::after {
    content:''; position:fixed; inset:0; pointer-events:none; z-index:9998;
    background: repeating-linear-gradient(0deg,transparent,transparent 3px,rgba(0,0,0,.04) 3px,rgba(0,0,0,.04) 4px);
  }

  ::-webkit-scrollbar { width: 3px; }
  ::-webkit-scrollbar-thumb { background: var(--b2); border-radius: 2px; }

  @keyframes glow {
    0%,100% { opacity:.5; box-shadow:0 0 4px var(--cyan); }
    50% { opacity:1; box-shadow:0 0 10px var(--cyan2); }
  }
  @keyframes kup {
    from { opacity:0; transform:translateY(10px); }
    to { opacity:1; transform:translateY(0); }
  }
  @keyframes td {
    0%,100% { opacity:.2; transform:translateY(0); }
    50% { opacity:1; transform:translateY(-3px); }
  }

  .live-dot {
    display:inline-block; width:6px; height:6px; border-radius:50%;
    background:var(--cyan); margin-right:4px;
    animation:glow 2s ease-in-out infinite; box-shadow:0 0 6px var(--cyan);
  }

  .typ-dot { width:5px; height:5px; border-radius:50%; background:var(--blue3); animation:td 1s ease-in-out infinite; display:inline-block; }
  .typ-dot:nth-child(2) { animation-delay:.15s; }
  .typ-dot:nth-child(3) { animation-delay:.3s; }
`;

const CHART_THEME = {
  tickStyle: { fontFamily: "'IBM Plex Mono'", fontSize: 9, fill: "#3a6490" },
  tooltipStyle: {
    backgroundColor: "#081628", border: "1px solid #1a4080",
    borderRadius: 6, fontFamily: "'IBM Plex Mono'", fontSize: 10, color: "#cce4ff"
  }
};

const CustomTooltip = ({ active, payload, label }) => {
  if (!active || !payload?.length) return null;
  return (
    <div style={CHART_THEME.tooltipStyle}>
      <div style={{ color: "#7aaad4", marginBottom: 4 }}>{label}</div>
      {payload.map((p, i) => (
        <div key={i} style={{ color: p.color }}>{p.name}: {p.value}</div>
      ))}
    </div>
  );
};

// ── Sidebar ──────────────────────────────────────────────────────────────────
function Sidebar() {
  const icons = [
    { label: "Dashboard", active: true, path: <><rect x="1" y="1" width="6" height="6" rx="1.5" fill="currentColor"/><rect x="9" y="1" width="6" height="6" rx="1.5" fill="currentColor"/><rect x="1" y="9" width="6" height="6" rx="1.5" fill="currentColor"/><rect x="9" y="9" width="6" height="6" rx="1.5" fill="currentColor"/></> },
    { label: "Metrics",   path: <path d="M2 13V7m3 6V4m3 9V6m3 7V2m3 11V5" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round"/> },
    { label: "Logs",      path: <><rect x="2" y="1.5" width="12" height="13" rx="2" stroke="currentColor" strokeWidth="1.4"/><path d="M5 5h6M5 8h6M5 11h3" stroke="currentColor" strokeWidth="1.2" strokeLinecap="round"/></> },
    { label: "History",   path: <><circle cx="8" cy="8" r="5.5" stroke="currentColor" strokeWidth="1.4"/><path d="M8 5v3.5l2 1.5" stroke="currentColor" strokeWidth="1.4" strokeLinecap="round"/></> },
  ];

  return (
    <div style={{ background:"var(--bg1)", borderRight:"1px solid var(--b0)", display:"flex", flexDirection:"column", alignItems:"center", padding:"16px 0", gap:4, position:"relative", zIndex:1 }}>
      <div style={{ width:30, height:30, borderRadius:8, background:"linear-gradient(145deg,var(--blue),var(--blue2))", display:"flex", alignItems:"center", justifyContent:"center", marginBottom:18, boxShadow:"0 0 20px rgba(26,110,232,.35)" }}>
        <svg width="15" height="15" viewBox="0 0 16 16" fill="none">
          <path d="M1 13 4.5 7l3 4 3-7L14 8" stroke="#fff" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"/>
        </svg>
      </div>

      {icons.map(({ label, active, path }) => (
        <div key={label} style={{ width:34, height:34, borderRadius:8, display:"flex", alignItems:"center", justifyContent:"center", cursor:"pointer", border:`1px solid ${active ? "var(--b2)" : "transparent"}`, background: active ? "var(--bg4)" : "transparent", color: active ? "var(--blue3)" : "var(--t3)", position:"relative" }}
          onMouseEnter={e => { if (!active) e.currentTarget.style.color = "var(--t2)"; }}
          onMouseLeave={e => { if (!active) e.currentTarget.style.color = "var(--t3)"; }}>
          <svg width="14" height="14" viewBox="0 0 16 16" fill="none">{path}</svg>
          <span style={{ position:"absolute", left:42, top:"50%", transform:"translateY(-50%)", background:"var(--bg4)", border:"1px solid var(--b1)", borderRadius:5, padding:"3px 8px", fontFamily:"var(--mono)", fontSize:10, color:"var(--t0)", whiteSpace:"nowrap", opacity:0, pointerEvents:"none", zIndex:20 }}
            className="tip">{label}</span>
        </div>
      ))}

      <div style={{ marginTop:"auto", width:28, height:28, borderRadius:"50%", background:"var(--bg3)", border:"1px solid var(--b2)", display:"flex", alignItems:"center", justifyContent:"center", fontFamily:"var(--mono)", fontSize:9, color:"var(--blue3)", fontWeight:500 }}>CF</div>
    </div>
  );
}

// ── KPI Card ──────────────────────────────────────────────────────────────────
function KpiCard({ label, value, delta, deltaClass, accentColor, delay }) {
  return (
    <div style={{
      background:"var(--bg2)", border:"1px solid var(--b0)", borderRadius:10,
      padding:"12px 14px", display:"flex", flexDirection:"column", gap:5,
      position:"relative", overflow:"hidden", cursor:"default",
      animation:`kup .45s ease ${delay}s both`,
      "--ac": accentColor,
    }}
      onMouseEnter={e => { e.currentTarget.style.borderColor = "var(--b2)"; e.currentTarget.style.transform = "translateY(-1px)"; }}
      onMouseLeave={e => { e.currentTarget.style.borderColor = "var(--b0)"; e.currentTarget.style.transform = ""; }}>
      <div style={{ position:"absolute", top:0, left:0, right:0, height:"1.5px", background:"var(--ac)", opacity:.6 }}/>
      <div style={{ fontFamily:"var(--mono)", fontSize:9, color:"var(--t2)", letterSpacing:".1em", textTransform:"uppercase" }}>{label}</div>
      <div style={{ fontFamily:"var(--mono)", fontSize:21, fontWeight:500, color:"#e8f6ff", lineHeight:1.1 }}>{value}</div>
      <div style={{ fontFamily:"var(--mono)", fontSize:9, color: deltaClass === "g" ? "var(--cyan)" : deltaClass === "r" ? "var(--red)" : "var(--amber)" }}>{delta}</div>
    </div>
  );
}

// ── Chart Card ────────────────────────────────────────────────────────────────
function ChartCard({ title, children }) {
  return (
    <div style={{ background:"var(--bg2)", border:"1px solid var(--b0)", borderRadius:10, padding:"13px 15px" }}>
      <div style={{ display:"flex", alignItems:"center", justifyContent:"space-between", marginBottom:11 }}>
        <span style={{ fontFamily:"var(--mono)", fontSize:9, color:"var(--t2)", letterSpacing:".1em", textTransform:"uppercase" }}>{title}</span>
      </div>
      {children}
    </div>
  );
}

// ── Dashboard ─────────────────────────────────────────────────────────────────
function Dashboard({ metrics, modelLabel, connStatus }) {
  const [clock, setClock] = useState("");

  useEffect(() => {
    const tick = () => {
      const n = new Date();
      setClock(n.toLocaleDateString("en-IN", { day:"2-digit", month:"short", year:"numeric" }).toUpperCase() + " " + n.toTimeString().slice(0,5));
    };
    tick();
    const id = setInterval(tick, 1000);
    return () => clearInterval(id);
  }, []);

  const months = metrics?.months || ["Jan","Feb","Mar","Apr","May","Jun"];
  const marginData = (metrics?.margin || [68,66,67,69,67,68.4]).map((v, i) => ({ m: months[i], v }));
  const churnData  = (metrics?.churn  || [2.7,2.9,2.8,3.0,2.9,3.1]).map((v, i) => ({ m: months[i], v }));
  const ltvData    = (metrics?.net_ltv|| [3200,3350,3500,3600,3630,3840]).map((v, i) => ({ m: months[i], v }));
  const runwayData = (() => {
    const cash = metrics?.cash || [5800,5500,5200,4900,4600,4300];
    const burn  = metrics?.burn || [300,300,300,300,300,300];
    return months.map((m, i) => ({ m, cash: cash[i], burn: burn[i] }));
  })();

  const signals = [
    { key:"CAC", status:"GREEN",  label:"Healthy" },
    { key:"LTV",  status:"GREEN",  label:"Strong" },
    { key:"Churn",status:"YELLOW", label:"Watch" },
    { key:"Burn", status:"YELLOW", label:"Monitor" },
    { key:"Runway",status:"GREEN", label:"14 mo" },
  ];
  const sigColor = { GREEN:"var(--green)", YELLOW:"var(--amber)", RED:"var(--red)" };

  return (
    <div style={{ display:"flex", flexDirection:"column", overflowY:"auto", padding:"22px", gap:16, position:"relative", zIndex:1 }}>
      {/* Header */}
      <div style={{ display:"flex", alignItems:"flex-end", justifyContent:"space-between", flexShrink:0 }}>
        <div>
          <h1 style={{ fontSize:18, fontWeight:700, color:"#ddf0ff", letterSpacing:"-.02em" }}>Financial Overview</h1>
          <p style={{ fontFamily:"var(--mono)", fontSize:9, color:"var(--t3)", letterSpacing:".1em", marginTop:2 }}>CFOBUDDY · STARVA · {modelLabel}</p>
        </div>
        <div style={{ fontFamily:"var(--mono)", fontSize:9, color:"var(--t3)", letterSpacing:".06em", textAlign:"right" }}>
          <span className="live-dot"/>
          <span>{clock}</span><br/>
          <span style={{ color: connStatus === "online" ? "var(--cyan)" : connStatus === "offline" ? "var(--red)" : "var(--t3)" }}>{connStatus}</span>
        </div>
      </div>

      {/* Signal chips */}
      <div style={{ display:"flex", gap:6, flexWrap:"wrap", flexShrink:0 }}>
        {signals.map(({ key, status, label }) => (
          <div key={key} style={{ display:"flex", alignItems:"center", gap:5, padding:"5px 9px", background:"var(--bg2)", border:"1px solid var(--b0)", borderRadius:5, fontFamily:"var(--mono)", fontSize:9, color:"var(--t2)" }}>
            <div style={{ width:6, height:6, borderRadius:"50%", background:sigColor[status], boxShadow:`0 0 5px ${sigColor[status]}`, flexShrink:0 }}/>
            <span style={{ color:"var(--t2)" }}>{key.toUpperCase()}</span>
            <span style={{ color:"var(--t3)" }}>·</span>
            <span style={{ color:"var(--t1)" }}>{label}</span>
          </div>
        ))}
      </div>

      {/* KPI Grid */}
      <div style={{ display:"grid", gridTemplateColumns:"repeat(3,1fr)", gap:8, flexShrink:0 }}>
        <KpiCard label="Gross Margin" value="68.4%" delta="▲ +2.1% MoM" deltaClass="g" accentColor="var(--cyan)" delay={.04}/>
        <KpiCard label="Runway"       value="14 mo"  delta="▼ −1 mo MoM"  deltaClass="w" accentColor="var(--blue2)" delay={.08}/>
        <KpiCard label="Net LTV"      value="₹3,840" delta="▲ +₹210 MoM"  deltaClass="g" accentColor="var(--blue3)" delay={.12}/>
        <KpiCard label="CAC"          value="₹420"   delta="▼ −₹18 MoM"   deltaClass="g" accentColor="var(--amber)" delay={.16}/>
        <KpiCard label="CAC Payback"  value="8.2 mo" delta="▼ −0.4 mo MoM" deltaClass="g" accentColor="var(--blue2)" delay={.20}/>
        <KpiCard label="Churn Rate"   value="3.1%"   delta="▲ +0.2% MoM"  deltaClass="r" accentColor="var(--red)"   delay={.24}/>
      </div>

      {/* 2-col charts */}
      <div style={{ display:"grid", gridTemplateColumns:"1fr 1fr", gap:8 }}>
        <ChartCard title="Gross Margin Trend">
          <ResponsiveContainer width="100%" height={118}>
            <LineChart data={marginData}>
              <XAxis dataKey="m" tick={CHART_THEME.tickStyle} axisLine={false} tickLine={false}/>
              <YAxis tick={CHART_THEME.tickStyle} axisLine={false} tickLine={false} domain={["auto","auto"]}/>
              <Tooltip content={<CustomTooltip/>}/>
              <Line type="monotone" dataKey="v" name="Margin %" stroke="#00e0b8" strokeWidth={2} dot={false}/>
            </LineChart>
          </ResponsiveContainer>
        </ChartCard>

        <ChartCard title="Monthly Churn">
          <ResponsiveContainer width="100%" height={118}>
            <LineChart data={churnData}>
              <XAxis dataKey="m" tick={CHART_THEME.tickStyle} axisLine={false} tickLine={false}/>
              <YAxis tick={CHART_THEME.tickStyle} axisLine={false} tickLine={false} domain={["auto","auto"]}/>
              <Tooltip content={<CustomTooltip/>}/>
              <Line type="monotone" dataKey="v" name="Churn %" stroke="#ff3d5a" strokeWidth={2} dot={false}/>
            </LineChart>
          </ResponsiveContainer>
        </ChartCard>
      </div>

      {/* LTV chart */}
      <ChartCard title="Net LTV — Cohort Analysis">
        <ResponsiveContainer width="100%" height={148}>
          <BarChart data={ltvData}>
            <XAxis dataKey="m" tick={CHART_THEME.tickStyle} axisLine={false} tickLine={false}/>
            <YAxis tick={CHART_THEME.tickStyle} axisLine={false} tickLine={false}/>
            <Tooltip content={<CustomTooltip/>}/>
            <Bar dataKey="v" name="Net LTV" fill="#2d88ff" radius={[3,3,0,0]}/>
          </BarChart>
        </ResponsiveContainer>
      </ChartCard>

      {/* Runway chart */}
      <ChartCard title="Cash vs Burn Rate">
        <ResponsiveContainer width="100%" height={130}>
          <LineChart data={runwayData}>
            <XAxis dataKey="m" tick={CHART_THEME.tickStyle} axisLine={false} tickLine={false}/>
            <YAxis tick={CHART_THEME.tickStyle} axisLine={false} tickLine={false}/>
            <Tooltip content={<CustomTooltip/>}/>
            <Legend wrapperStyle={{ fontFamily:"'IBM Plex Mono'", fontSize:9, color:"var(--t3)" }}/>
            <Line type="monotone" dataKey="cash" name="Cash ₹k" stroke="#1a6ee8" strokeWidth={2} dot={false}/>
            <Line type="monotone" dataKey="burn" name="Burn ₹k" stroke="#ff3d5a" strokeWidth={2} dot={false}/>
          </LineChart>
        </ResponsiveContainer>
      </ChartCard>
    </div>
  );
}

// ── Chat ──────────────────────────────────────────────────────────────────────
const INITIAL_MSG = [{ role:"bot", text:"Hi — I'm your CFO Buddy running on Llama 3.2 locally.\n\nI can help with unit economics, discount what-ifs, fulfillment signals, LTV, CAC, churn and growth metrics.\n\nWhat do you want to dig into?" }];
const SUGGESTIONS = ["Show dashboard signals","Analyse unit economics","Calculate LTV and CAC","What is our runway?","Test a 15% discount"];

function Chat({ model, connStatus, onMetrics }) {
  const [messages, setMessages] = useState(INITIAL_MSG);
  const [input, setInput]       = useState("");
  const [busy, setBusy]         = useState(false);
  const [showSugg, setShowSugg] = useState(true);
  const msgsRef = useRef(null);
  const taRef   = useRef(null);

  const scroll = () => { if (msgsRef.current) msgsRef.current.scrollTop = msgsRef.current.scrollHeight; };

  useEffect(() => { scroll(); }, [messages, busy]);

  const send = useCallback(async (text) => {
    const txt = (text ?? input).trim();
    if (!txt || busy) return;
    setInput("");
    setShowSugg(false);
    setMessages(m => [...m, { role:"user", text:txt }]);
    setBusy(true);

    try {
      const r = await fetch(API + "/chat", {
        method:"POST",
        headers:{ "Content-Type":"application/json" },
        body: JSON.stringify({ message: txt }),
      });
      if (r.ok) {
        const d = await r.json();
        setMessages(m => [...m, { role:"bot", text: d.response || "(no response)" }]);
        if (d.metrics) onMetrics(d.metrics);
      } else {
        setMessages(m => [...m, { role:"bot", text:`Server error: ${r.status}` }]);
      }
    } catch {
      setMessages(m => [...m, { role:"bot", text:"Cannot connect to backend server." }]);
    } finally {
      setBusy(false);
    }
  }, [input, busy, onMetrics]);

  const reset = async () => {
    try { await fetch(API + "/chat", { method:"POST", headers:{ "Content-Type":"application/json" }, body: JSON.stringify({ message:"", reset:true }) }); } catch {}
    setMessages([{ role:"bot", text:"Conversation reset. What would you like to explore?" }]);
    setShowSugg(true);
  };

  const onKey = (e) => {
    if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); send(); }
  };

  const offline = connStatus === "offline";

  return (
    <div style={{ display:"flex", flexDirection:"column", height:"100vh", background:"var(--bg1)", borderLeft:"1px solid var(--b0)", position:"relative", zIndex:1 }}>
      {/* Header */}
      <div style={{ padding:"13px 16px", borderBottom:"1px solid var(--b0)", display:"flex", alignItems:"center", gap:9, flexShrink:0 }}>
        <div style={{ width:7, height:7, borderRadius:"50%", background:"var(--cyan)", boxShadow:"0 0 8px var(--cyan)", animation:"glow 2s ease-in-out infinite" }}/>
        <span style={{ fontSize:13, fontWeight:600, color:"#ddf0ff" }}>CFO Buddy</span>
        <span style={{ marginLeft:"auto", fontFamily:"var(--mono)", fontSize:9, color:"var(--t3)", letterSpacing:".06em" }}>{model}</span>
      </div>

      {/* Messages */}
      <div ref={msgsRef} style={{ flex:1, overflowY:"auto", padding:"14px 13px", display:"flex", flexDirection:"column", gap:10 }}>
        {messages.map((msg, i) => (
          <div key={i} style={{ display:"flex", flexDirection:"column", maxWidth:"90%", alignSelf: msg.role==="user" ? "flex-end" : "flex-start", alignItems: msg.role==="user" ? "flex-end" : "flex-start" }}>
            <div style={{ padding:"9px 13px", fontSize:13, lineHeight:1.7, whiteSpace:"pre-wrap", wordBreak:"break-word",
              background: msg.role==="user" ? "var(--bg4)" : "var(--bg2)",
              border: `1px solid ${msg.role==="user" ? "var(--b2)" : "var(--b0)"}`,
              borderRadius: msg.role==="user" ? "10px 10px 2px 10px" : "2px 10px 10px 10px",
              color:"var(--t0)" }}>
              {msg.text}
            </div>
          </div>
        ))}
        {busy && (
          <div style={{ display:"flex", gap:5, alignItems:"center", padding:"10px 14px", background:"var(--bg2)", border:"1px solid var(--b0)", borderRadius:"2px 10px 10px 10px", alignSelf:"flex-start" }}>
            <span className="typ-dot"/><span className="typ-dot"/><span className="typ-dot"/>
          </div>
        )}
      </div>

      {/* Suggestions */}
      {showSugg && (
        <div style={{ padding:"0 13px 10px", display:"flex", flexDirection:"column", gap:4 }}>
          {SUGGESTIONS.map(s => (
            <button key={s} onClick={() => send(s)}
              style={{ background:"transparent", border:"1px solid var(--b0)", borderRadius:6, padding:"7px 11px", textAlign:"left", fontSize:12, fontFamily:"var(--sans)", color:"var(--t2)", cursor:"pointer", transition:"all .15s" }}
              onMouseEnter={e => { e.currentTarget.style.borderColor="var(--blue2)"; e.currentTarget.style.color="var(--t0)"; e.currentTarget.style.background="var(--bg2)"; }}
              onMouseLeave={e => { e.currentTarget.style.borderColor="var(--b0)"; e.currentTarget.style.color="var(--t2)"; e.currentTarget.style.background="transparent"; }}>
              {s}
            </button>
          ))}
        </div>
      )}

      {/* Offline error */}
      {offline && (
        <div style={{ margin:"0 13px 8px", padding:"8px 12px", background:"rgba(255,61,90,.07)", border:"1px solid rgba(255,61,90,.25)", borderRadius:6, fontFamily:"var(--mono)", fontSize:10, color:"var(--red)" }}>
          Backend offline — run: <strong>uvicorn server:app --reload --port 8000</strong>
        </div>
      )}

      {/* Input */}
      <div style={{ padding:"10px 13px", borderTop:"1px solid var(--b0)", display:"flex", gap:7, alignItems:"flex-end", flexShrink:0 }}>
        <textarea ref={taRef} value={input} onChange={e => setInput(e.target.value)} onKeyDown={onKey}
          rows={1} placeholder="Ask about your financials…"
          style={{ flex:1, background:"var(--bg2)", border:"1px solid var(--b0)", borderRadius:8, padding:"9px 12px", fontSize:13, fontFamily:"var(--sans)", color:"var(--t0)", resize:"none", outline:"none", lineHeight:1.5, maxHeight:120, transition:"border-color .15s" }}
          onFocus={e => e.target.style.borderColor="var(--blue)"}
          onBlur={e => e.target.style.borderColor="var(--b0)"}/>

        <button onClick={reset} title="Reset conversation"
          style={{ width:36, height:36, background:"transparent", border:"1px solid var(--b0)", borderRadius:8, cursor:"pointer", display:"flex", alignItems:"center", justifyContent:"center", flexShrink:0 }}
          onMouseEnter={e => e.currentTarget.style.borderColor="var(--b2)"}
          onMouseLeave={e => e.currentTarget.style.borderColor="var(--b0)"}>
          <svg width="13" height="13" viewBox="0 0 16 16" fill="none">
            <path d="M2.5 8A5.5 5.5 0 1 1 4 12" stroke="var(--t1)" strokeWidth="1.6" strokeLinecap="round"/>
            <path d="M2.5 12.5V8H7" stroke="var(--t1)" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round"/>
          </svg>
        </button>

        <button onClick={() => send()} disabled={!input.trim() || busy}
          style={{ width:36, height:36, background: (!input.trim()||busy) ? "var(--bg3)" : "var(--blue)", border:"none", borderRadius:8, cursor: (!input.trim()||busy) ? "default" : "pointer", display:"flex", alignItems:"center", justifyContent:"center", flexShrink:0, transition:"background .15s, box-shadow .15s" }}
          onMouseEnter={e => { if (input.trim()&&!busy) { e.currentTarget.style.background="var(--blue2)"; e.currentTarget.style.boxShadow="0 0 14px rgba(26,110,232,.45)"; }}}
          onMouseLeave={e => { e.currentTarget.style.background=(!input.trim()||busy)?"var(--bg3)":"var(--blue)"; e.currentTarget.style.boxShadow=""; }}>
          <svg width="13" height="13" viewBox="0 0 16 16" fill="none">
            <path d="M2 8h12M9 3l5 5-5 5" stroke="#fff" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"/>
          </svg>
        </button>
      </div>
    </div>
  );
}

// ── App ───────────────────────────────────────────────────────────────────────
export default function App() {
  const [connStatus, setConnStatus] = useState("connecting…");
  const [model, setModel]           = useState("llama3.2:3b");
  const [modelLabel, setModelLabel] = useState("LLAMA3.2");
  const [metrics, setMetrics]       = useState(null);

  const ping = useCallback(async () => {
    try {
      const r = await fetch(API + "/health");
      if (r.ok) {
        const d = await r.json();
        setConnStatus("online");
        setModel(d.model || "llama3.2:3b");
        setModelLabel((d.model || "llama3.2").toUpperCase());
        return;
      }
    } catch {}
    setConnStatus("offline");
  }, []);

  useEffect(() => {
    ping();
    const id = setInterval(ping, 15000);
    return () => clearInterval(id);
  }, [ping]);

  return (
    <>
      <style>{css}</style>
      <div style={{ position:"relative", zIndex:1, display:"grid", gridTemplateColumns:"50px 1fr 390px", height:"100vh" }}>
        <Sidebar/>
        <Dashboard metrics={metrics} modelLabel={modelLabel} connStatus={connStatus}/>
        <Chat model={model} connStatus={connStatus} onMetrics={setMetrics}/>
      </div>
    </>
  );
}