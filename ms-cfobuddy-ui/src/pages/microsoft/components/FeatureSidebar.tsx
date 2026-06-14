// @ts-nocheck
import React from "react";
import { C } from "./theme";

const ICONS = {
  command: (
    <>
      <rect x="1" y="1" width="6" height="6" rx="1.5" fill="currentColor"/>
      <rect x="9" y="1" width="6" height="6" rx="1.5" fill="currentColor"/>
      <rect x="1" y="9" width="6" height="6" rx="1.5" fill="currentColor"/>
      <rect x="9" y="9" width="6" height="6" rx="1.5" fill="currentColor"/>
    </>
  ),
  metrics: (
    <path d="M2 13V7m3 6V4m3 9V6m3 7V2m3 11V5"
          stroke="currentColor" strokeWidth="1.6" strokeLinecap="round"/>
  ),
  compare: (
    <>
      {/* Two stacked-pane split icon: left vertical card vs right vertical card */}
      <rect x="1.5" y="2" width="5.5" height="12" rx="1.2"
            stroke="currentColor" strokeWidth="1.3" fill="none"/>
      <rect x="9"   y="2" width="5.5" height="12" rx="1.2"
            stroke="currentColor" strokeWidth="1.3" fill="none"/>
      <path d="M3 5h2.5M3 7.5h2.5M3 10h2"
            stroke="currentColor" strokeWidth="1" strokeLinecap="round"/>
      <path d="M10.5 5h2.5M10.5 7.5h2.5M10.5 10h2"
            stroke="currentColor" strokeWidth="1" strokeLinecap="round"/>
    </>
  ),
  signals: (
    <>
      <circle cx="8" cy="8" r="1.8" fill="currentColor"/>
      <circle cx="8" cy="8" r="4.5" stroke="currentColor" strokeWidth="1.2" fill="none"/>
      <circle cx="8" cy="8" r="7" stroke="currentColor" strokeWidth="1" fill="none" opacity=".55"/>
    </>
  ),
  agents: (
    <>
      <circle cx="5" cy="6" r="2.5" stroke="currentColor" strokeWidth="1.3" fill="none"/>
      <circle cx="11" cy="6" r="2.5" stroke="currentColor" strokeWidth="1.3" fill="none"/>
      <path d="M1 14c0-2 2-3.3 4-3.3M15 14c0-2-2-3.3-4-3.3"
            stroke="currentColor" strokeWidth="1.3" strokeLinecap="round" fill="none"/>
    </>
  ),
  logs: (
    <>
      <rect x="2" y="1.5" width="12" height="13" rx="2"
            stroke="currentColor" strokeWidth="1.4" fill="none"/>
      <path d="M5 5h6M5 8h6M5 11h3"
            stroke="currentColor" strokeWidth="1.2" strokeLinecap="round"/>
    </>
  ),
  history: (
    <>
      <circle cx="8" cy="8" r="5.5" stroke="currentColor" strokeWidth="1.4" fill="none"/>
      <path d="M8 5v3.5l2 1.5"
            stroke="currentColor" strokeWidth="1.4" strokeLinecap="round"/>
    </>
  ),
  skills: (
    <>
      <path d="M8 1.8 2 4.5l6 2.7 6-2.7-6-2.7Z"
            stroke="currentColor" strokeWidth="1.3" strokeLinejoin="round" fill="none"/>
      <path d="M2 8.5l6 2.7 6-2.7M2 12l6 2.7 6-2.7"
            stroke="currentColor" strokeWidth="1.3" strokeLinejoin="round" fill="none"/>
    </>
  ),
  tools: (
    <>
      {/* Crossed wrench + screwdriver — the universal "tools" mark */}
      <path d="M9.5 3a3 3 0 0 1 3 4.2L14 8.7l-1.3 1.3-1.5-1.5a3 3 0 0 1-4.2-3l1.6 1.6 1.4-1.4L8.4 4.1A3 3 0 0 1 9.5 3Z"
            stroke="currentColor" strokeWidth="1.2" strokeLinejoin="round" fill="none"/>
      <path d="M7 9.2l-4.2 4.2a1 1 0 0 0 0 1.4l.4.4a1 1 0 0 0 1.4 0L8.8 11"
            stroke="currentColor" strokeWidth="1.2" strokeLinejoin="round" fill="none"/>
    </>
  ),
  guide: (
    <>
      {/* Central node */}
      <circle cx="3.5" cy="8" r="1.8" stroke="currentColor" strokeWidth="1.3" fill="none"/>
      {/* Three branch leaves */}
      <circle cx="12.5" cy="3.5" r="1.5" stroke="currentColor" strokeWidth="1.3" fill="none"/>
      <circle cx="12.5" cy="8"   r="1.5" stroke="currentColor" strokeWidth="1.3" fill="none"/>
      <circle cx="12.5" cy="12.5" r="1.5" stroke="currentColor" strokeWidth="1.3" fill="none"/>
      {/* Connector lines */}
      <path d="M5.3 8 L11 3.5 M5.3 8 L11 8 M5.3 8 L11 12.5"
            stroke="currentColor" strokeWidth="1.1" fill="none" opacity=".75"/>
    </>
  ),
  settings: (
    <g transform="scale(1.15) translate(-1, -1)">
      <circle cx="8" cy="8" r="3" fill="none" stroke="currentColor" strokeWidth="1.3"/>
      <circle cx="8" cy="8" r="1.2" fill="currentColor"/>
      <path d="M8 1.5c.3 0 .6.1.8.3l1.2-1.2c.2-.2.5-.2.7 0 .2.2.2.5 0 .7L9.5 2.8c.4.4.7.9.7 1.5 0 .6-.3 1.1-.7 1.5l1.2 1.2c.2.2.2.5 0 .7-.2.2-.5.2-.7 0l-1.2-1.2c-.2.2-.5.3-.8.3s-.6-.1-.8-.3l-1.2 1.2c-.2.2-.5.2-.7 0-.2-.2-.2-.5 0-.7l1.2-1.2c-.4-.4-.7-.9-.7-1.5 0-.6.3-1.1.7-1.5L3.8 2.8c-.2-.2-.2-.5 0-.7.2-.2.5-.2.7 0l1.2 1.2c.2-.2.5-.3.8-.3M14 8c0-.3.1-.6.3-.8l1.2-1.2c.2-.2.2-.5 0-.7-.2-.2-.5-.2-.7 0l-1.2 1.2c-.4-.4-.9-.7-1.5-.7-.6 0-1.1.3-1.5.7l-1.2-1.2c-.2-.2-.5-.2-.7 0-.2.2-.2.5 0 .7l1.2 1.2c-.2.2-.3.5-.3.8s.1.6.3.8l-1.2 1.2c-.2.2-.2.5 0 .7.2.2.5.2.7 0l1.2-1.2c.4.4.9.7 1.5.7.6 0 1.1-.3 1.5-.7l1.2 1.2c.2.2.5.2.7 0 .2-.2.2-.5 0-.7l-1.2-1.2c.2-.2.3-.5.3-.8"
            fill="currentColor" opacity="0"/>
      <path d="M7.5 2c.3 0 .5.2.5.5s-.2.5-.5.5H7c-1.1 0-2 .9-2 2s.9 2 2 2h.5c.3 0 .5.2.5.5s-.2.5-.5.5H7c-1.7 0-3-1.3-3-3s1.3-3 3-3h.5Z"
            fill="currentColor" opacity="0"/>
      <g transform="translate(8,8)">
        <circle cx="0" cy="-4.2" r="0.9" fill="currentColor" opacity="0.6"/>
        <circle cx="2.97" cy="-2.97" r="0.9" fill="currentColor" opacity="0.6"/>
        <circle cx="4.2" cy="0" r="0.9" fill="currentColor" opacity="0.6"/>
        <circle cx="2.97" cy="2.97" r="0.9" fill="currentColor" opacity="0.6"/>
        <circle cx="0" cy="4.2" r="0.9" fill="currentColor" opacity="0.6"/>
        <circle cx="-2.97" cy="2.97" r="0.9" fill="currentColor" opacity="0.6"/>
        <circle cx="-4.2" cy="0" r="0.9" fill="currentColor" opacity="0.6"/>
        <circle cx="-2.97" cy="-2.97" r="0.9" fill="currentColor" opacity="0.6"/>
      </g>
    </g>
  ),
  chat: (
    <>
      <path d="M3 3h10a1 1 0 0 1 1 1v6a1 1 0 0 1-1 1H8l-3 3v-3H3a1 1 0 0 1-1-1V4a1 1 0 0 1 1-1Z"
            stroke="currentColor" strokeWidth="1.4" strokeLinejoin="round" fill="none"/>
      <circle cx="6" cy="7" r=".8" fill="currentColor"/>
      <circle cx="9" cy="7" r=".8" fill="currentColor"/>
    </>
  ),
  sun: (
    <>
      <circle cx="8" cy="8" r="3" stroke="currentColor" strokeWidth="1.4" fill="none"/>
      <path d="M8 1v1.5M8 13.5V15M1 8h1.5M13.5 8H15M3.1 3.1l1.1 1.1M11.8 11.8l1.1 1.1M3.1 12.9l1.1-1.1M11.8 4.2l1.1-1.1"
            stroke="currentColor" strokeWidth="1.4" strokeLinecap="round"/>
    </>
  ),
  moon: (
    <path d="M13 9.5A5.5 5.5 0 1 1 6.5 3a4.5 4.5 0 0 0 6.5 6.5Z"
          stroke="currentColor" strokeWidth="1.4" strokeLinejoin="round" fill="none"/>
  ),
};

const FEATURES = [
  { key: "command",  label: "Command Center" },
  { key: "metrics",  label: "Financial Simulation" },
  { key: "compare",  label: "Compare Response" },
  { key: "signals",  label: "Live Signals"   },
  { key: "agents",   label: "list of agents available"   },
  { key: "skills",   label: "list of skills available"         },
  { key: "tools",    label: "list of tools available"          },
  { key: "guide",    label: "How-To Map"     },
  { key: "logs",     label: "Logs"           },
  { key: "history",  label: "History"        },
];

function NavBtn({ active, accent = "#00B14F", onClick, title, children, glow = false }) {
  return (
    <button
      onClick={onClick}
      title={title}
      style={{
        position: "relative",
        width: 38, height: 38, borderRadius: 8,
        display: "flex", alignItems: "center", justifyContent: "center",
        cursor: "pointer",
        border: `1px solid ${active ? `${accent}55` : "transparent"}`,
        background: active ? `${accent}14` : "transparent",
        color: active ? accent : C.t2,
        transition: "all .15s",
        boxShadow: glow ? `0 0 10px ${accent}40` : "none",
      }}
      onMouseEnter={(e) => {
        if (active) return;
        e.currentTarget.style.color = C.t0;
        e.currentTarget.style.background = C.bg2;
      }}
      onMouseLeave={(e) => {
        if (active) return;
        e.currentTarget.style.color = C.t2;
        e.currentTarget.style.background = "transparent";
      }}
    >
      <svg width="15" height="15" viewBox="0 0 16 16" fill="none">{children}</svg>
      {active && (
        <span style={{
          position: "absolute", left: -7, top: 8, bottom: 8,
          width: 2, borderRadius: 2, background: accent,
        }}/>
      )}
    </button>
  );
}

export default function FeatureSidebar({
  view, onViewChange, chatOpen, onToggleChat,
  theme = "dark", onToggleTheme,
  onOpenSettings,
}) {
  return (
    <div style={{
      background: C.bg1,
      borderRight: `1px solid ${C.b0}`,
      display: "flex", flexDirection: "column", alignItems: "center",
      padding: "14px 0", gap: 4,
      width: 56, flexShrink: 0,
      fontFamily: "var(--font-ui)",
    }}>
      {/* Brand mark — Microsoft logo */}
      <div title="Microsoft Command Center" style={{
        width: 32, height: 32, borderRadius: 8,
        display: "flex", alignItems: "center", justifyContent: "center",
        marginBottom: 6,
      }}>
        <svg width="24" height="24" viewBox="0 0 24 24" xmlns="http://www.w3.org/2000/svg">
          <rect x="2" y="2" width="9" height="9" fill="#f25022"/>
          <rect x="13" y="2" width="9" height="9" fill="#7fba00"/>
          <rect x="2" y="13" width="9" height="9" fill="#00a4ef"/>
          <rect x="13" y="13" width="9" height="9" fill="#ffb900"/>
        </svg>
      </div>

      <div style={{
        fontFamily: "var(--font-mono)", fontSize: 7, color: C.t3,
        letterSpacing: ".18em", textTransform: "uppercase",
        marginBottom: 14, fontWeight: 500,
      }}>
        MSFT
      </div>

      {/* Feature buttons */}
      {FEATURES.map(f => (
        <NavBtn
          key={f.key}
          active={view === f.key}
          onClick={() => onViewChange(f.key)}
          title={f.label}
        >
          {ICONS[f.key]}
        </NavBtn>
      ))}

      {/* Spacer */}
      <div style={{ flex: 1, minHeight: 12 }}/>

      {/* Theme toggle (UI_CONTEXT §2A — sun=light, moon=dark) */}
      <NavBtn
        title={theme === "dark" ? "Switch to light theme" : "Switch to dark theme"}
        onClick={onToggleTheme}
        accent={C.primary}
      >
        {theme === "dark" ? ICONS.sun : ICONS.moon}
      </NavBtn>

      {/* Divider */}
      <div style={{
        width: 24, height: 1, background: C.b0, margin: "4px 0",
      }}/>

      {/* Settings — opens the settings modal */}
      <NavBtn title="Settings" onClick={onOpenSettings}>
        {ICONS.settings}
      </NavBtn>

      {/* Chat toggle */}
      <NavBtn
        title={chatOpen ? "Hide agent chat" : "Show agent chat"}
        onClick={onToggleChat}
        active={!chatOpen}
        accent={C.primary}
        glow={!chatOpen}
      >
        {ICONS.chat}
      </NavBtn>

      {/* User avatar — 32×32 circle, bg3, b1 border, mono CEO (UI_CONTEXT §7) */}
      <div title="CEO" style={{
        marginTop: 8,
        width: 32, height: 32, borderRadius: "50%",
        background: C.bg3, border: `1px solid ${C.b1}`,
        display: "flex", alignItems: "center", justifyContent: "center",
        fontFamily: "var(--font-mono)", fontSize: 9, color: C.primary,
        fontWeight: 600, letterSpacing: ".06em",
      }}>
        CEO
      </div>
    </div>
  );
}
