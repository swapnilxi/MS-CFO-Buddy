// @ts-nocheck
import { useState, useEffect, useCallback, Component } from "react";

import MicrosoftCommandCenter   from "./MicrosoftCommandCenter";
import FeatureSidebar      from "./FeatureSidebar";
import AgentChatPanel      from "./AgentChatPanel";
import PlaceholderView     from "./PlaceholderView";
import AgentRosterView     from "./AgentRosterView";
import SettingsModal       from "./SettingsModal";
import SkillsView          from "./skills/SkillsView";
import ToolsView           from "./tools/ToolsView";
import MindmapView         from "./MindmapView";
import CompareResponseView from "./CompareResponseView";
import LoggerView          from "./LoggerView";
import UnitEconomics       from "../../../components/unit_economics/UnitEconomics";
import { C, applyTheme, getStoredTheme, setStoredTheme } from "./theme";
import { FluentIcon }      from "../../../components/icons";

const API = import.meta.env.VITE_API_URL || "http://127.0.0.1:8000";

/**
 * Global stylesheet — owns both theme palettes (UI_CONTEXT §2 & §2A) and the
 * @font-face declarations for Inter (UI_CONTEXT §1).
 *
 * Toggling `documentElement.dataset.theme` between "dark" / "light" swaps the
 * --bg / --b / --t / --heading variables. Brand + status colors stay constant.
 */
const GLOBAL_CSS = `
  /* ────── FONTS ────── */
  /* Segoe UI Variable — Microsoft's system font (available on Windows).
     Cascadia Code — Microsoft's monospace font. Both fall back gracefully. */

  *, *::before, *::after { box-sizing: border-box; margin: 0; padding: 0; }

  /* ────── DARK THEME (default) — Fluent 2 Dark ────── */
  :root {
    --bg0:#1B1B1F; --bg1:#2B2B30; --bg2:#323236; --bg3:#3B3B3F;
    --b0: #404045; --b1: #505055; --b2: #6B6B70;
    --t0: #FFFFFF; --t1: #D1D1D6; --t2: #8E8E93; --t3: #636366;
    --heading: #FFFFFF;

    /* font families — Fluent 2 / Microsoft system fonts */
    --font-ui:      "Segoe UI Variable", "Segoe UI", system-ui, -apple-system, sans-serif;
    --font-display: "Segoe UI Variable", "Segoe UI", system-ui, sans-serif;
    --font-mono:    "Cascadia Code", "Cascadia Mono", "Consolas", ui-monospace, monospace;

    /* legacy aliases used by imported components */
    --bg4:   var(--bg3);
    --blue:  #0078D4;  --blue2: #2B88D8;  --blue3: #5B5FC7;
    --cyan:  #0078D4;  --cyan2: #2B88D8;
    --green: #107C10;  --amber: #FFB900;  --red:   #D13438;
    --b3:    var(--b2);
    --mono:  var(--font-mono);
    --sans:  var(--font-ui);
  }

  /* ────── LIGHT THEME — Fluent 2 Light ────── */
  :root[data-theme="light"] {
    --bg0:#FFFFFF; --bg1:#FFFFFF; --bg2:#FFFFFF; --bg3:#F0F0F0;
    --b0: #E5E5E5; --b1: #D1D1D1; --b2: #B3B3B3;
    --t0: #242424; --t1: #424242; --t2: #707070; --t3: #A0A0A0;
    --heading: #1A1A1A;

    /* Legacy aliases — light-mode-friendly values. */
    --bg4: var(--bg3);
    --blue: #0078D4; --blue2: #2B88D8; --blue3: #005A9E;
    --cyan: #0078D4; --cyan2: #2B88D8;
  }

  html, body, #root {
    height: 100%; overflow: hidden;
    background: var(--bg0); color: var(--t0);
    font-family: var(--font-ui);
    -webkit-font-smoothing: antialiased;
    -moz-osx-font-smoothing: grayscale;
  }

  /* Tabular numbers everywhere — KPI values, deltas, axes. */
  [data-mono="1"], .mono, monospace { font-variant-numeric: tabular-nums; }

  ::-webkit-scrollbar { width: 4px; height: 4px; }
  ::-webkit-scrollbar-thumb { background: var(--b1); border-radius: 2px; }
  ::-webkit-scrollbar-thumb:hover { background: var(--b2); }
  ::selection { background: #0078D433; color: var(--heading); }

  @keyframes pulse        { 0%,100% { opacity: .5; } 50% { opacity: 1; } }
  @keyframes ms-glow    { 0%,100% { opacity:.6; box-shadow:0 0 4px #0078D4; }
                            50%      { opacity:1; box-shadow:0 0 10px #0078D4; } }
  @keyframes ms-td      { 0%,100% { opacity:.4; transform:scale(0.8); }
                            50%      { opacity:1;   transform:scale(1.2); } }
  @keyframes flash-update { 0%   { background:rgba(0,120,212,.14); border-color:#0078D4; }
                            100% { background: var(--bg2); border-color: var(--b0); } }
  @keyframes cfobuddy-ai-gradient {
    0%   { background-position: 0% 50%; }
    50%  { background-position: 100% 50%; }
    100% { background-position: 0% 50%; }
  }

  .typ-dot {
    width: 7px; height: 7px; border-radius: 50%;
    background: #0078D4; display: inline-block;
    animation: ms-td 0.8s ease-in-out infinite;
    box-shadow: 0 0 6px rgba(0,120,212,.6);
  }
  .typ-dot:nth-child(2) { animation-delay: .15s; }
  .typ-dot:nth-child(3) { animation-delay: .3s; }

  .live-dot {
    display: inline-block; width: 6px; height: 6px; border-radius: 50%;
    background: #0078D4; margin-right: 6px;
    animation: pulse 2s ease-in-out infinite;
    box-shadow: 0 0 6px #0078D4;
  }
`;

class ErrorBoundary extends Component {
  constructor(props) { super(props); this.state = { error: null }; }
  static getDerivedStateFromError(err) { return { error: err }; }
  componentDidCatch(err, info) { console.error("[Microsoft Command Center crash]", err, info); }
  render() {
    if (this.state.error) {
      return (
        <div style={{
          display: "flex", flexDirection: "column", alignItems: "center",
          justifyContent: "center", height: "100vh", gap: 16,
          background: C.bg0, fontFamily: "var(--font-mono)",
        }}>
          <div style={{ fontSize: 11, color: C.red, letterSpacing: ".08em" }}>
            RENDER ERROR
          </div>
          <div style={{ fontSize: 11, color: C.t2, maxWidth: 420, textAlign: "center", lineHeight: 1.7 }}>
            {String(this.state.error?.message || this.state.error)}
          </div>
          <button onClick={() => this.setState({ error: null })}
            style={{
              padding: "8px 20px", background: C.bg3,
              border: `1px solid ${C.b2}`, borderRadius: 6,
              color: C.primary, fontFamily: "var(--font-mono)", fontSize: 10, cursor: "pointer",
            }}>
            RESET VIEW
          </button>
        </div>
      );
    }
    return this.props.children;
  }
}

export default function CommandLayout({ onLogout, userName }:
  { onLogout?: () => void; userName?: string } = {}) {
  const [view,           setView]           = useState("command");
  const [chatOpen,       setChatOpen]       = useState(true);
  const [connStatus,     setConnStatus]     = useState("connecting…");
  const [model,          setModel]          = useState("llama3.2:3b");
  const [selectedAgents, setSelectedAgents] = useState([]);
  const [theme,          setTheme]          = useState(getStoredTheme());
  const [settingsOpen,   setSettingsOpen]   = useState(false);
  const [, setMetrics]                       = useState(null);
  const [chatInjection,  setChatInjection]  = useState(null);

  /* Apply the theme attribute to <html> whenever theme changes. */
  useEffect(() => {
    applyTheme(theme);
    setStoredTheme(theme);
  }, [theme]);

  /* On the Compare tab the user already has two response columns competing
     for horizontal space — auto-collapse the chat sidebar when they enter
     this view so they get the full width by default. The toggle button on
     the left rail still works if they want to reopen it. */
  useEffect(() => {
    if (view === "compare") setChatOpen(false);
  }, [view]);

  const toggleTheme = useCallback(() => {
    setTheme(t => (t === "dark" ? "light" : "dark"));
  }, []);

  const ping = useCallback(async () => {
    try {
      const r = await fetch(API + "/health");
      if (r.ok) {
        const d = await r.json();
        setConnStatus("online");
        setModel(d.model || "llama3.2:3b");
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

  const handleMetrics = useCallback((raw) => {
    if (!raw) { setMetrics(null); return; }
    try {
      const required = ["months", "margin", "churn", "net_ltv", "cash", "burn"];
      const ok = required.every(k => Array.isArray(raw[k]) && raw[k].length > 0);
      setMetrics(ok ? raw : null);
    } catch { setMetrics(null); }
  }, []);

  const sendToChat = useCallback((text, options = {}) => {
    const msg = (text || "").trim();
    if (!msg) return;
    setChatOpen(true);
    const id = (globalThis.crypto?.randomUUID?.()
      || `${Date.now()}-${Math.random().toString(16).slice(2)}`);
    setChatInjection({ id, text: msg, ...options });
  }, []);

  let centerNode = null;
  switch (view) {
    case "command":
      centerNode = <MicrosoftCommandCenter onSendToChat={sendToChat}/>;
      break;
    case "metrics":
      centerNode = <UnitEconomics onSendToChat={sendToChat}/>;
      break;
    case "compare":
      centerNode = <CompareResponseView/>;
      break;
    case "signals":
      centerNode = (
        <PlaceholderView
          title="Live Signals"
          subtitle="REAL-TIME · ALL VERTICALS"
          icon={<FluentIcon name="satellite" size={18} />}
          lines={[
            "Streaming green/amber/red signals from every vertical (Food, Car, Pay).",
            "Tripwires fire when a metric crosses a configured threshold.",
            "Ask the Risk Manager or Cashflow Sentinel agent to populate this view.",
          ]}
        />
      );
      break;
    case "agents":
      centerNode = <AgentRosterView/>;
      break;
    case "skills":
      centerNode = <SkillsView/>;
      break;
    case "tools":
      centerNode = <ToolsView/>;
      break;
    case "guide":
      centerNode = <MindmapView/>;
      break;
    case "logs":
      centerNode = <LoggerView/>;
      break;
    case "history":
      centerNode = (
        <PlaceholderView
          title="Conversation History"
          subtitle="ARCHIVED SESSIONS · REPLAYABLE"
          icon={<FluentIcon name="clock" size={18} />}
          lines={[
            "All past chat sessions, grouped by workflow.",
            "Click any session to replay the conversation with full context.",
            "Sessions auto-snapshot the dashboard state at the time of the chat.",
          ]}
        />
      );
      break;
    default:
      centerNode = <MicrosoftCommandCenter onSendToChat={sendToChat}/>;
  }

  return (
    <ErrorBoundary>
      <style>{GLOBAL_CSS}</style>

      <div style={{
        display: "grid",
        /* Third column collapses to 0px when chat is closed instead of
           being removed from the grid entirely. That lets us keep the
           AgentChatPanel mounted (clipped by overflow:hidden below) so
           its conversation, file uploads, voice state, and workflow
           selection survive collapse/expand and tab switches. */
        gridTemplateColumns: chatOpen ? "56px 1fr 400px" : "56px 1fr 0px",
        /* Explicit row pins the track to 100vh; without this the row
           defaults to auto (content height), which lets a tall chat thread
           stretch the row past the viewport and clip the footer. */
        gridTemplateRows: "100vh",
        height: "100vh", width: "100vw", overflow: "hidden",
        background: C.bg0, color: C.t0,
        fontFamily: "var(--font-ui)",
        transition: "grid-template-columns .25s ease",
      }}>
        {/* LEFT: feature icons + theme toggle */}
        <FeatureSidebar
          view={view}
          onViewChange={setView}
          chatOpen={chatOpen}
          onToggleChat={() => setChatOpen(o => !o)}
          theme={theme}
          onToggleTheme={toggleTheme}
          onOpenSettings={() => setSettingsOpen(true)}
        />

        {/* CENTER: active feature view */}
        <div style={{
          position: "relative", overflow: "hidden",
          background: C.bg0, color: C.t0,
        }}>
          {centerNode}
        </div>

        {/* RIGHT: collapsible chat. Always mounted so state (messages,
            uploads, workflow selection, voice) persists across tab
            switches and chat collapse/expand. When chatOpen is false
            the grid's 3rd column is 0px wide and this wrapper clips
            the panel via overflow:hidden — the panel keeps running in
            the React tree but is visually hidden. */}
        <div style={{
          overflow: "hidden",
          // pointerEvents off when hidden so nothing in the clipped
          // panel can steal clicks meant for the center view.
          pointerEvents: chatOpen ? "auto" : "none",
        }}>
          <AgentChatPanel
            model={model}
            connStatus={connStatus}
            onMetrics={handleMetrics}
            selectedAgents={selectedAgents}
            onAgentsChange={setSelectedAgents}
            onCollapse={() => setChatOpen(false)}
            onLogout={onLogout}
            userName={userName}
            injectedMessage={chatInjection}
          />
        </div>
      </div>

      {/* Floating reopen button when chat is collapsed */}
      {!chatOpen && (
        <button
          onClick={() => setChatOpen(true)}
          title="Open agent chat"
          style={{
            position: "fixed", top: 18, right: 18, zIndex: 9999,
            display: "flex", alignItems: "center", gap: 6,
            padding: "8px 14px", background: C.bg2,
            border: `1px solid ${C.primary}`, borderRadius: 8,
            fontFamily: "var(--font-mono)", fontSize: 10, letterSpacing: ".1em",
            color: C.primary, cursor: "pointer", fontWeight: 700,
            boxShadow: "0 6px 22px rgba(0,120,215,.25)",
          }}>
          {/* Brand mark — Microsoft logo */}
          <div title="Microsoft Command Center" style={{
            width: 12, height: 12, display: "flex", alignItems: "center", justifyContent: "center",
          }}>
            <svg width="12" height="12" viewBox="0 0 24 24" xmlns="http://www.w3.org/2000/svg">
              <rect x="2" y="2" width="9" height="9" fill="#f25022"/>
              <rect x="13" y="2" width="9" height="9" fill="#7fba00"/>
              <rect x="2" y="13" width="9" height="9" fill="#00a4ef"/>
              <rect x="13" y="13" width="9" height="9" fill="#ffb900"/>
            </svg>
          </div>
          <span>MSFT AGENTS</span>
          <span style={{ color: C.t3 }}>‹</span>
        </button>
      )}

      {/* Settings overlay — controlled here, opened from the sidebar */}
      <SettingsModal
        open={settingsOpen}
        onClose={() => setSettingsOpen(false)}
      />
    </ErrorBoundary>
  );
}
