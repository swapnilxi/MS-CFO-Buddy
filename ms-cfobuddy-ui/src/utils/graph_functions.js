const fs = require('fs');

const path = 'app/Components/CFOBuddy-FE/CFOBuddyPanel.tsx';
let content = fs.readFileSync(path, 'utf8');

// 1. Add imports at the top
const imports = `
import { computeMetrics } from "../../utils/metrics_compute";
import SliderPanel from "../StressTester/sliderpanel";
import MetricsGrid from "../StressTester/metricsgrid";
import BreakEvenChart from "../StressTester/BreakEvenChart";
`;
content = content.replace('import { FormEvent', imports + 'import { FormEvent');

// 2. Add state to CFOBuddyPanel
const stateInsert = `
  const [inputs, setInputs] = useState({ cac:420, arpu:320, churn:3.1, margin:68 });
  const [agentOpen, setAgentOpen] = useState(false);
  const stressMetrics = useMemo(() => computeMetrics(inputs), [inputs]);
  const handleInputsChange = (key, val) => setInputs(prev => ({ ...prev, [key]: val }));
`;
content = content.replace('const [messages, setMessages] = useState(INITIAL_MSG);', 'const [messages, setMessages] = useState(INITIAL_MSG);\n' + stateInsert);

// 3. Update Dashboard signature and content
const newDashboard = `function Dashboard({ inputs, handleInputsChange, stressMetrics, setAgentOpen }) {
  return (
    <div style={{ padding:"24px 32px" }}>
      {/* Header */}
      <h1 style={{ fontSize:20, fontWeight:700, marginBottom:4, color:"#cce4ff" }}>
        Unit Economics Stress Tester
      </h1>
      <p style={{ fontSize:12, color:"#3a6490", marginBottom:28, fontFamily:"var(--mono)" }}>
        STARVA · MOVE SLIDERS TO SEE REAL-TIME IMPACT
      </p>

      {/* Main grid — charts left, sliders right */}
      <div style={{ display:"grid", gridTemplateColumns:"1fr 340px", gap:24, maxWidth:1100 }}>

        {/* LEFT — KPI cards + chart */}
        <div style={{ display:"flex", flexDirection:"column", gap:16 }}>
          <MetricsGrid metrics={stressMetrics}/>
          <BreakEvenChart projection={stressMetrics.projection} breakEvenMonth={stressMetrics.breakEvenMonth}/>
        </div>

        {/* RIGHT — sliders + agent button */}
        <div style={{ display:"flex", flexDirection:"column", gap:16 }}>
          <div style={{ background:"#081628", border:"1px solid #0d2240",
            borderRadius:10, padding:"20px" }}>
            <SliderPanel values={inputs} onChange={handleInputsChange}/>
          </div>

          {/* Agent button */}
          <button
            onClick={() => setAgentOpen(true)}
            style={{
              width:"100%", padding:"12px", background:"#1a6ee8",
              border:"none", borderRadius:8, color:"#fff", fontSize:13,
              fontFamily:"var(--mono)", cursor:"pointer",
              boxShadow:"0 0 20px rgba(26,110,232,0.3)",
            }}
            onMouseEnter={e => e.currentTarget.style.background="#2d88ff"}
            onMouseLeave={e => e.currentTarget.style.background="#1a6ee8"}>
            ⟶ Ask Agent 
          </button>
        </div>
      </div>
    </div>
  );
}`;
content = content.replace(/function Dashboard\(\{.*?\}\) \{[\s\S]*?(?=function MetricsView)/, newDashboard + '\n\n');

// 4. Update the render layout
const layoutRegex = /<div style={{ position:"relative", zIndex:1, display:"grid", gridTemplateColumns:"50px 1fr 390px", overflow:"hidden", height:"calc\(100vh - 64px\)" }}>([\s\S]*?)<Chat.*?\/>\s*<\/div>/;
const newLayout = `<div style={{ position:"relative", zIndex:1, display:"grid", gridTemplateColumns:"50px 1fr", overflow:"hidden", height:"calc(100vh - 64px)" }}>
        <Sidebar activeTab={activeTab} setActiveTab={setActiveTab} onToggleRag={() => setRagSidebarOpen(true)}/>
        <div style={{ flex:1, overflowY:"auto" }}>
          {activeTab === "Dashboard" && <Dashboard inputs={inputs} handleInputsChange={handleInputsChange} stressMetrics={stressMetrics} setAgentOpen={setAgentOpen}/>}
          {activeTab === "Metrics" && <MetricsView />}
          {activeTab === "History" && <HistoryView messages={messages} transcriptEntries={transcriptEntries} />}
        </div>
        
        {/* Chat Drawer */}
        {agentOpen && (
          <div
            onClick={() => setAgentOpen(false)}
            style={{
              position:"fixed", inset:0, background:"rgba(0,0,0,0.6)",
              zIndex:10, backdropFilter:"blur(2px)",
            }}
          />
        )}
        <div style={{
          position:"fixed", top:0, right:0, height:"100vh", width:420,
          background:"#050f1e", borderLeft:"1px solid #0d2240",
          zIndex:11,
          transform: agentOpen ? "translateX(0)" : "translateX(100%)",
          transition:"transform 0.3s ease",
          display:"flex", flexDirection:"column",
        }}>
          {/* Close button for Chat drawer */}
          <div style={{ display:"flex", alignItems:"center", justifyContent:"flex-end", padding:"16px 24px 0 24px" }}>
            <button onClick={() => setAgentOpen(false)} style={{ background:"transparent", border:"1px solid #0d2240", borderRadius:6, color:"#7aaad4", cursor:"pointer", width:32, height:32, display:"flex", alignItems:"center", justifyContent:"center" }}>✕</button>
          </div>
          <div style={{ flex:1, overflow:"hidden", display:"flex", flexDirection:"column" }}>
            <Chat model={model} connStatus={connStatus} onMetrics={setMetrics} voiceState={voiceState} micLevel={micLevel} onStartVoice={startVoiceSession} onStopVoice={stopVoiceSession} messages={messages} setMessages={setMessages}/>
          </div>
        </div>
      </div>`;
content = content.replace(layoutRegex, newLayout);

fs.writeFileSync(path, content);
console.log('Refactor complete');
