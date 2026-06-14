import os
import re

path = '../grab-cfobuddy-ui/src/pages/grab/components/GrabCommandCenter.tsx'
with open(path, 'r', encoding='utf-8') as f:
    content = f.read()

# 1. Inject the Mock Data for sub-services right after FINANCIAL_SERVICES_DATA
mock_data = """
const SUB_SERVICES_DATA = {
  Azure: {
    q4Snapshot: [
      { name: "Q3 2026 YoY Growth", value: 31, unit: "%", color: BRAND.food },
      { name: "AI Lift Contribution", value: 16, unit: "pts", color: BRAND.car },
    ],
    kpis: [
      { label: "YoY Constant Currency Growth", value: "+31%" },
      { label: "AI Point Lift", value: "+16 points" },
      { label: "Cloud Margin", value: "~67%" }
    ],
    explanation: "Azure revenue growth continues to meet high expectations, primarily driven by a 16-point lift from AI services. The ongoing scaling of AI infrastructure is placing slight pressure on gross margins, but absolute revenue scales tremendously."
  },
  Office: {
    q4Snapshot: [
      { name: "Q3 2026 Paid Seats YoY", value: 8, unit: "%", color: BRAND.food },
      { name: "Revenue Growth YoY", value: 14, unit: "%", color: BRAND.car },
    ],
    kpis: [
      { label: "Paid Seats Growth", value: "+8%" },
      { label: "Revenue Growth", value: "+14%" },
      { label: "E5 Adoption", value: "Accelerating" }
    ],
    explanation: "Office 365 Commercial revenue grew 14%, fueled by continued momentum in E5 upgrades and a solid 8% growth in paid seats. Copilot adoption among enterprise customers is beginning to contribute to ARPU expansion."
  },
  Xbox: {
    q4Snapshot: [
      { name: "Q3 2026 Gaming YoY", value: 51, unit: "%", color: BRAND.food },
      { name: "Xbox Content YoY", value: 62, unit: "%", color: BRAND.car },
    ],
    kpis: [
      { label: "Gaming Revenue Growth", value: "+51%" },
      { label: "Content & Services Growth", value: "+62%" },
      { label: "Hardware Growth", value: "-31%" }
    ],
    explanation: "Gaming revenue surged 51% YoY, heavily driven by the Activision Blizzard acquisition. Xbox content and services revenue grew 62%, offsetting a sharp decline in console hardware sales as the cycle matures."
  }
};

function SubServiceTab({ service }) {
  const data = SUB_SERVICES_DATA[service];
  if (!data) return null;

  return (
    <div style={{ padding: "20px 24px", display: "flex", flexDirection: "column", gap: 16, height: "100%", overflowY: "auto" }}>
      <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between" }}>
        <div>
          <h1 style={{ fontFamily: BRAND.fontDisplay, fontSize: 20, fontWeight: 800, color: BRAND.heading }}>{service}</h1>
          <p style={{ fontFamily: BRAND.fontMono, fontSize: 11, color: BRAND.t2, letterSpacing: ".08em", fontWeight: 600 }}>SUB-SERVICE METRICS · Q3 2026</p>
        </div>
      </div>
      <div style={{ display: "grid", gridTemplateColumns: "2fr 1fr", gap: 16 }}>
        <ChartCard title={`${service} Growth Snapshot`} accent={BRAND.t1}>
          <ResponsiveContainer width="100%" height={240}>
            <BarChart data={data.q4Snapshot} layout="vertical" margin={{ left: 0, right: 30, top: 10, bottom: 0 }}>
              <XAxis type="number" tick={TICK} axisLine={false} tickLine={false} />
              <YAxis dataKey="name" type="category" tick={TICK} axisLine={false} tickLine={false} width={130} />
              <Tooltip content={<CT />} />
              <Bar dataKey="value" name="Value" radius={[0, 4, 4, 0]}>
                {data.q4Snapshot.map((p) => <Cell key={p.name} fill={p.color} />)}
              </Bar>
            </BarChart>
          </ResponsiveContainer>
        </ChartCard>
        <div style={{ display: "flex", flexDirection: "column", gap: 16 }}>
          {data.kpis.map((kpi, i) => (
             <div key={i} style={{ background: BRAND.bg2, border: `1px solid ${BRAND.b0}`, padding: 16, borderRadius: 10 }}>
               <div style={{ fontFamily: BRAND.fontMono, fontSize: 10, color: BRAND.t1, textTransform: "uppercase" }}>{kpi.label}</div>
               <div style={{ fontSize: 24, fontWeight: 700, color: BRAND.heading, marginTop: 4 }}>{kpi.value}</div>
             </div>
          ))}
        </div>
      </div>
      <div style={{ background: BRAND.bg2, border: `1px solid ${BRAND.b0}`, padding: 16, borderRadius: 10 }}>
        <div style={{ fontFamily: BRAND.fontMono, fontSize: 11, color: BRAND.t2, letterSpacing: ".04em", marginBottom: 8 }}>AI ANALYSIS</div>
        <div style={{ fontSize: 13, lineHeight: 1.65, color: BRAND.t0 }}>{data.explanation}</div>
      </div>
    </div>
  );
}
"""

content = content.replace('/* ─── Overall Tab ───────────────────────────────────────────────────────── */', mock_data + '\n/* ─── Overall Tab ───────────────────────────────────────────────────────── */')

# 2. Replace TabBar
new_tab_bar = """
/* ─── Tab Bar ───────────────────────────────────────────────────────── */
function TabBar({ active, setActive }) {
  const [showDropdown, setShowDropdown] = useState(false);
  const tabs = [
    { id: "Microsoft Overall Financials",  label: "Microsoft Overall Financials",  icon: "globe", color: BRAND.grab },
    { id: "Intelligent Cloud", label: "Intelligent Cloud", icon: "trendingUp", color: BRAND.food },
    { id: "Productivity",  label: "Productivity",  icon: "briefcase", color: BRAND.car  },
    { id: "Personal Computing",  label: "Personal Computing",  icon: "gear", color: BRAND.pay  },
  ];
  
  const subServices = ["Azure", "Office", "Xbox"];

  return (
    <div style={{ display: "flex", gap: 4, padding: "0 24px", borderBottom: `1px solid ${BRAND.b0}`, background: BRAND.bg1, flexShrink: 0, position: "relative" }}>
      {tabs.map(t => {
        const isActive = active === t.id;
        return (
          <button
            key={t.id}
            onClick={() => { setActive(t.id); setShowDropdown(false); }}
            style={{
              background: "transparent", border: "none", cursor: "pointer",
              padding: "12px 18px", display: "flex", alignItems: "center", gap: 7,
              fontFamily: BRAND.fontMono, fontSize: 11, fontWeight: isActive ? 700 : 400,
              color: isActive ? t.color : BRAND.t2,
              borderBottom: `2px solid ${isActive ? t.color : "transparent"}`,
              marginBottom: -1, transition: "all .15s",
            }}
          >
            <span style={{ display: "inline-flex", alignItems: "center" }}>{t.icon && ICON_MAP[t.icon]?.(16)}</span>
            <span>{t.label}</span>
          </button>
        );
      })}
      
      {/* Dropdown Button */}
      <div style={{ position: "relative" }}>
          <button
            onClick={() => setShowDropdown(!showDropdown)}
            style={{
              background: "transparent", border: "none", cursor: "pointer",
              padding: "12px 18px", display: "flex", alignItems: "center", gap: 7,
              fontFamily: BRAND.fontMono, fontSize: 11, fontWeight: subServices.includes(active) ? 700 : 400,
              color: subServices.includes(active) ? BRAND.grab : BRAND.t2,
              borderBottom: `2px solid ${subServices.includes(active) ? BRAND.grab : "transparent"}`,
              marginBottom: -1, transition: "all .15s",
            }}
          >
            <span style={{ display: "inline-flex", alignItems: "center" }}>{ICON_MAP["list"]?.(16)}</span>
            <span>See other metrices ▾</span>
          </button>
          
          {showDropdown && (
              <div style={{
                  position: "absolute", top: "100%", left: 0, background: BRAND.bg0, 
                  border: `1px solid ${BRAND.b0}`, borderRadius: 8, padding: 8, 
                  display: "flex", flexDirection: "column", gap: 4, zIndex: 100, minWidth: 160,
                  boxShadow: "0 4px 12px rgba(0,0,0,0.2)"
              }}>
                  {subServices.map(s => (
                      <button 
                          key={s}
                          onClick={() => { setActive(s); setShowDropdown(false); }}
                          style={{
                              background: "transparent", border: "none", cursor: "pointer",
                              padding: "8px 12px", textAlign: "left", borderRadius: 4,
                              fontFamily: BRAND.fontMono, fontSize: 11, color: active === s ? BRAND.grab : BRAND.t0,
                          }}
                          onMouseOver={(e) => e.currentTarget.style.background = BRAND.bg2}
                          onMouseOut={(e) => e.currentTarget.style.background = "transparent"}
                      >
                          {s}
                      </button>
                  ))}
              </div>
          )}
      </div>
    </div>
  );
}
"""

# Regex substitution for TabBar
content = re.sub(r'/\* ─── Tab Bar ───────────────────────────────────────────────────────── \*/\nfunction TabBar.*?return \(.*?\);\n}', new_tab_bar, content, flags=re.DOTALL)

# 3. Add SubServiceTabs to root component rendering
root_replacement = """        {activeTab === "Microsoft Overall Financials"  && <OverallTab setActiveTab={setActiveTab} />}
        {activeTab === "Intelligent Cloud" && <CloudTab onSendToChat={onSendToChat} />}
        {activeTab === "Productivity"  && <ProductivityTab onSendToChat={onSendToChat} />}
        {activeTab === "Personal Computing"  && <FinancialServicesTab onSendToChat={onSendToChat} />}
        {["Azure", "Office", "Xbox"].includes(activeTab) && <SubServiceTab service={activeTab} />}"""

content = re.sub(r'\{activeTab === "Microsoft Overall Financials".*?\{activeTab === "Personal Computing"  && <FinancialServicesTab onSendToChat=\{onSendToChat\} />\}', root_replacement, content, flags=re.DOTALL)

with open(path, 'w', encoding='utf-8') as f:
    f.write(content)

print("Dropdown added!")
