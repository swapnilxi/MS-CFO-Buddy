// @ts-nocheck
import { useState, useEffect, useCallback } from "react";
import { C } from "./theme";
import { FALLBACK_AGENTS } from "../../../components/agents/agents";
import { FluentIcon, ICON_MAP } from "../../../components/icons";

const API = import.meta.env.VITE_API_URL || "http://127.0.0.1:8000";
const STORAGE_KEY = "Microsoft-settings-v1";

/**
 * Local settings store. Persists to localStorage. Shape is stable so that
 * once the backend exposes POST /settings, the same payload can be sent
 * up without translation.
 */
const DEFAULT_SETTINGS = {
  profile: {
    name:     "",
    role:     "CEO",
    email:    "",
    timezone: "America/Los_Angeles",
  },
  model: {
    provider:    "bedrock",                  // bedrock | ollama | anthropic | openai
    name:        "deepseek.v3.2",            // active Bedrock model ID
    temperature: 0.4,
    ollama_url:  "http://127.0.0.1:11434",
    aws_region:  "us-east-1",                // used when provider = bedrock
  },
  apiKeys: {
    anthropic:           "",
    openai:              "",
    aws_access_key_id:   "",
    aws_secret_access_key: "",
    aws_session_token:   "",
  },
  voice: {
    enabled:        true,
    provider:       "nova-sonic",            // nova-sonic (AWS Bedrock)
    model:          "amazon.nova-sonic-v1:0",
    voice_id:       "matthew",               // matthew | tiffany | amy
    aws_region:     "us-east-1",
    ws_url:         import.meta.env.VITE_VOICE_WS_URL || "ws://localhost:8000/ws",
  },
  agents: {
    /* by agent id → enabled flag */
  },
};

function loadSettings() {
  try {
    const raw = localStorage.getItem(STORAGE_KEY);
    if (!raw) return DEFAULT_SETTINGS;
    const parsed = JSON.parse(raw);
    return {
      profile:  { ...DEFAULT_SETTINGS.profile,  ...(parsed.profile  || {}) },
      model:    { ...DEFAULT_SETTINGS.model,    ...(parsed.model    || {}) },
      apiKeys:  { ...DEFAULT_SETTINGS.apiKeys,  ...(parsed.apiKeys  || {}) },
      voice:    { ...DEFAULT_SETTINGS.voice,    ...(parsed.voice    || {}) },
      agents:   { ...DEFAULT_SETTINGS.agents,   ...(parsed.agents   || {}) },
    };
  } catch { return DEFAULT_SETTINGS; }
}

function saveSettings(s) {
  try { localStorage.setItem(STORAGE_KEY, JSON.stringify(s)); } catch {}
}

const TABS = [
  { id: "profile",  label: "Profile",  icon: "people" },
  { id: "model",    label: "Model",    icon: "brain" },
  { id: "voice",    label: "Voice",    icon: "microphone" },
  { id: "keys",     label: "API Keys", icon: "key" },
  { id: "agents",   label: "Agents",   icon: "brain" },
];

const MODEL_PROVIDERS = [
  { id: "bedrock",   label: "AWS Bedrock",          hint: "deepseek.v3.2, anthropic.claude-3-5-sonnet, amazon.nova-pro …" },
  { id: "ollama",    label: "Ollama (local)",       hint: "llama3.2, qwen, mistral …" },
  { id: "anthropic", label: "Anthropic (Claude)",   hint: "claude-opus-4-7, claude-sonnet-4-6 …" },
  { id: "openai",    label: "OpenAI (GPT)",         hint: "gpt-4o, gpt-4-turbo, o1 …" },
];

const MODEL_PRESETS = {
  bedrock:   ["deepseek.v3.2", "anthropic.claude-3-5-sonnet-20240620-v1:0", "anthropic.claude-3-5-haiku-20241022-v1:0", "amazon.nova-pro-v1:0", "meta.llama3-1-70b-instruct-v1:0"],
  ollama:    ["llama3.2:3b", "llama3.2:1b", "qwen2.5:7b", "mistral:7b"],
  anthropic: ["claude-opus-4-7", "claude-sonnet-4-6", "claude-haiku-4-5"],
  openai:    ["gpt-4o", "gpt-4-turbo", "gpt-4o-mini", "o1-preview"],
};

/* When the user switches provider, snap the model name to that provider's
   first preset so the input doesn't show an ID that doesn't exist for the
   new provider (e.g. "deepseek.v3.2" when switching to OpenAI). */
const DEFAULT_MODEL_NAME = Object.fromEntries(
  Object.entries(MODEL_PRESETS).map(([k, v]) => [k, v[0]])
);

const AWS_BEDROCK_REGIONS = [
  "us-east-1", "us-west-2", "eu-west-1", "ap-southeast-1",
  "ap-southeast-2", "ap-northeast-1",
];

const TIMEZONES = ["America/Los_Angeles", "America/New_York", "America/Chicago", "Europe/London",
                   "Europe/Dublin", "Europe/Amsterdam", "Asia/Singapore", "UTC"];

export default function SettingsModal({ open, onClose }) {
  const [tab, setTab]           = useState("profile");
  const [settings, setSettings] = useState(DEFAULT_SETTINGS);
  const [agents, setAgents]     = useState(FALLBACK_AGENTS);
  const [savedAt, setSavedAt]   = useState(null);
  const [showKey, setShowKey]   = useState({
    anthropic: false, openai: false,
    aws_access_key_id: false, aws_secret_access_key: false, aws_session_token: false,
  });

  useEffect(() => {
    setSettings(loadSettings());
  }, [open]);

  useEffect(() => {
    let alive = true;
    fetch(API + "/agents")
      .then(r => r.ok ? r.json() : null)
      .then(d => { if (alive && d?.agents?.length) setAgents(d.agents); })
      .catch(() => {});
    return () => { alive = false; };
  }, []);

  /* Esc to close */
  useEffect(() => {
    if (!open) return;
    const onKey = (e) => { if (e.key === "Escape") onClose(); };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [open, onClose]);

  const update = useCallback((section, key, value) => {
    setSettings(s => ({ ...s, [section]: { ...s[section], [key]: value } }));
  }, []);

  const toggleAgent = useCallback((id) => {
    setSettings(s => ({
      ...s,
      agents: { ...s.agents, [id]: s.agents[id] === false ? true : false },
    }));
  }, []);

  const handleSave = () => {
    saveSettings(settings);
    setSavedAt(Date.now());
    /* Best-effort: tell the backend if it exposes /settings */
    fetch(API + "/settings", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(settings),
    }).catch(() => {});
    setTimeout(() => setSavedAt(null), 2200);
  };

  const handleReset = () => {
    if (!confirm("Reset all settings to defaults?")) return;
    setSettings(DEFAULT_SETTINGS);
    saveSettings(DEFAULT_SETTINGS);
  };

  if (!open) return null;

  return (
    <div
      onClick={onClose}
      style={{
        position: "fixed", inset: 0, zIndex: 10000,
        background: "rgba(0,0,0,.55)", backdropFilter: "blur(3px)",
        display: "flex", alignItems: "center", justifyContent: "center",
        padding: 24,
      }}>
      <div
        onClick={e => e.stopPropagation()}
        style={{
          width: "min(880px, 100%)", height: "min(620px, 100%)",
          background: C.bg1, border: `1px solid ${C.b1}`, borderRadius: 14,
          display: "grid", gridTemplateColumns: "210px 1fr",
          overflow: "hidden",
          boxShadow: "0 24px 60px rgba(0,0,0,.5)",
          fontFamily: C.fontUi, color: C.t0,
        }}>

        {/* Sidebar */}
        <aside style={{
          background: C.bg2, borderRight: `1px solid ${C.b0}`,
          padding: "18px 12px", display: "flex", flexDirection: "column", gap: 4,
        }}>
          <div style={{
            fontFamily: C.fontDisplay, fontSize: 18, fontWeight: 800,
            color: C.heading, padding: "0 8px 12px",
            display: "flex", alignItems: "center", justifyContent: "center",
          }}>
            <svg width="24" height="24" viewBox="0 0 16 16" fill="none">
              <g transform="scale(1.15) translate(-1, -1)">
                <circle cx="8" cy="8" r="3" stroke="currentColor" strokeWidth="1.3" fill="none"/>
                <circle cx="8" cy="8" r="1.2" fill="currentColor"/>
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
            </svg>
          </div>
          {TABS.map(t => {
            const on = tab === t.id;
            return (
              <button key={t.id} onClick={() => setTab(t.id)}
                style={{
                  display: "flex", alignItems: "center", gap: 9,
                  padding: "8px 10px", borderRadius: 7,
                  cursor: "pointer", textAlign: "left",
                  background: on ? `${C.primary}1A` : "transparent",
                  border: `1px solid ${on ? `${C.primary}55` : "transparent"}`,
                  color: on ? C.primary : C.t1,
                  fontFamily: C.fontUi, fontSize: 12.5, fontWeight: on ? 600 : 500,
                  transition: "all .12s",
                }}
                onMouseEnter={e => { if (!on) e.currentTarget.style.background = C.bg3; }}
                onMouseLeave={e => { if (!on) e.currentTarget.style.background = "transparent"; }}>
                <span style={{ fontSize: 14, width: 16, textAlign: "center", display: "inline-flex", justifyContent: "center" }}>
                  <FluentIcon name={t.icon} size={14} />
                </span>
                <span>{t.label}</span>
              </button>
            );
          })}

          <div style={{ flex: 1 }}/>

          <button onClick={handleReset}
            style={{
              padding: "7px 10px", borderRadius: 6,
              background: "transparent", border: `1px solid ${C.b0}`,
              cursor: "pointer", color: C.t2,
              fontFamily: C.fontMono, fontSize: 10, letterSpacing: ".08em",
            }}
            onMouseEnter={e => { e.currentTarget.style.borderColor = C.red; e.currentTarget.style.color = C.red; }}
            onMouseLeave={e => { e.currentTarget.style.borderColor = C.b0; e.currentTarget.style.color = C.t2; }}>
            RESET DEFAULTS
          </button>
        </aside>

        {/* Main panel */}
        <main style={{
          display: "flex", flexDirection: "column",
          background: C.bg1, overflow: "hidden",
        }}>
          {/* Header */}
          <header style={{
            padding: "14px 22px", borderBottom: `1px solid ${C.b0}`,
            display: "flex", alignItems: "center", gap: 10,
          }}>
            <h2 style={{
              fontFamily: C.fontDisplay, fontSize: 16, fontWeight: 700,
              color: C.heading, letterSpacing: "-.01em",
            }}>
              {TABS.find(t => t.id === tab)?.label}
            </h2>
            <span style={{
              fontFamily: C.fontMono, fontSize: 9, color: C.t3,
              letterSpacing: ".12em", marginTop: 2,
            }}>
              {tab === "keys" ? "STORED LOCALLY · NEVER LOGGED" : "PERSISTED TO BROWSER"}
            </span>
            <button onClick={onClose} title="Close"
              style={{
                marginLeft: "auto", width: 28, height: 28, borderRadius: 6,
                background: "transparent", border: `1px solid ${C.b0}`,
                cursor: "pointer", color: C.t2,
                display: "flex", alignItems: "center", justifyContent: "center",
                fontFamily: C.fontMono, fontSize: 14, lineHeight: 1,
              }}
              onMouseEnter={e => { e.currentTarget.style.borderColor = C.b2; e.currentTarget.style.color = C.t0; }}
              onMouseLeave={e => { e.currentTarget.style.borderColor = C.b0; e.currentTarget.style.color = C.t2; }}>
              ✕
            </button>
          </header>

          {/* Body */}
          <div style={{
            flex: 1, overflowY: "auto", padding: "20px 22px",
            display: "flex", flexDirection: "column", gap: 14,
          }}>
            {tab === "profile" && (
              <ProfileTab values={settings.profile} update={(k, v) => update("profile", k, v)}/>
            )}
            {tab === "model" && (
              <ModelTab values={settings.model} update={(k, v) => update("model", k, v)}/>
            )}
            {tab === "voice" && (
              <VoiceTab values={settings.voice} update={(k, v) => update("voice", k, v)}/>
            )}
            {tab === "keys" && (
              <KeysTab values={settings.apiKeys}
                update={(k, v) => update("apiKeys", k, v)}
                showKey={showKey} setShowKey={setShowKey}/>
            )}
            {tab === "agents" && (
              <AgentsTab agents={agents}
                state={settings.agents}
                toggle={toggleAgent}/>
            )}
          </div>

          {/* Footer */}
          <footer style={{
            padding: "12px 22px", borderTop: `1px solid ${C.b0}`,
            display: "flex", alignItems: "center", gap: 10,
          }}>
            <span style={{ fontFamily: C.fontMono, fontSize: 10, color: savedAt ? C.green : C.t3, letterSpacing: ".08em" }}>
              {savedAt ? "✓ SAVED" : "UNSAVED CHANGES PERSIST WHEN YOU PRESS SAVE"}
            </span>
            <div style={{ flex: 1 }}/>
            <button onClick={onClose}
              style={{
                padding: "8px 16px", borderRadius: 8,
                background: "transparent", border: `1px solid ${C.b0}`,
                color: C.t1, fontFamily: C.fontUi, fontSize: 12, cursor: "pointer",
              }}
              onMouseEnter={e => e.currentTarget.style.borderColor = C.b2}
              onMouseLeave={e => e.currentTarget.style.borderColor = C.b0}>
              Cancel
            </button>
            <button onClick={handleSave}
              style={{
                padding: "8px 18px", borderRadius: 8,
                background: C.primary, border: `1px solid ${C.primary}`,
                color: "#fff", fontFamily: C.fontUi, fontSize: 12, fontWeight: 600,
                cursor: "pointer",
              }}
              onMouseEnter={e => e.currentTarget.style.boxShadow = `0 0 14px ${C.primary}73`}
              onMouseLeave={e => e.currentTarget.style.boxShadow = ""}>
              Save changes
            </button>
          </footer>
        </main>
      </div>
    </div>
  );
}

/* ─── Reusable form atoms ─────────────────────────────────────────────── */
function Field({ label, hint, children }) {
  return (
    <label style={{ display: "flex", flexDirection: "column", gap: 5 }}>
      <span style={{
        fontFamily: C.fontMono, fontSize: 9, color: C.t2,
        letterSpacing: ".12em", textTransform: "uppercase",
      }}>{label}</span>
      {children}
      {hint && (
        <span style={{ fontFamily: C.fontMono, fontSize: 9, color: C.t3, letterSpacing: ".04em" }}>
          {hint}
        </span>
      )}
    </label>
  );
}

const inputStyle = {
  background: C.bg2, border: `1px solid ${C.b0}`, borderRadius: 7,
  padding: "9px 11px", color: C.t0, fontFamily: C.fontUi, fontSize: 13,
  outline: "none", transition: "border-color .15s",
} as const;

function Input(props) {
  return (
    <input {...props} style={{ ...inputStyle, ...(props.style || {}) }}
      onFocus={e => e.target.style.borderColor = C.b2}
      onBlur={e => e.target.style.borderColor = C.b0}/>
  );
}

function Select({ value, onChange, options, style = {} }) {
  return (
    <select value={value} onChange={onChange}
      style={{ ...inputStyle, cursor: "pointer", ...style }}>
      {options.map(o => (
        <option key={o.value ?? o} value={o.value ?? o}
          style={{ background: C.bg2, color: C.t0 }}>
          {o.label ?? o}
        </option>
      ))}
    </select>
  );
}

/* ─── Tabs ────────────────────────────────────────────────────────────── */
function ProfileTab({ values, update }) {
  return (
    <>
      <SectionTitle title="Your details" hint="Used in the chat header and agent context."/>
      <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 12 }}>
        <Field label="Full name">
          <Input value={values.name} onChange={e => update("name", e.target.value)}
            placeholder="e.g. Anthony Tan"/>
        </Field>
        <Field label="Role">
          <Select value={values.role} onChange={e => update("role", e.target.value)}
            options={["CEO", "CFO", "COO", "CTO", "Founder", "Analyst", "Other"]}/>
        </Field>
        <Field label="Email">
          <Input type="email" value={values.email}
            onChange={e => update("email", e.target.value)}
            placeholder="you@Microsoft.com"/>
        </Field>
        <Field label="Timezone">
          <Select value={values.timezone} onChange={e => update("timezone", e.target.value)}
            options={TIMEZONES}/>
        </Field>
      </div>
    </>
  );
}

function ModelTab({ values, update }) {
  const presets = MODEL_PRESETS[values.provider] || [];
  /* Snap the model name to the new provider's default if the current name
     isn't valid for the new provider. Avoids stale IDs leaking across
     providers (e.g. "deepseek.v3.2" still showing after switching to OpenAI). */
  const switchProvider = (id) => {
    update("provider", id);
    const validForNew = (MODEL_PRESETS[id] || []).includes(values.name);
    if (!validForNew) {
      update("name", DEFAULT_MODEL_NAME[id] || "");
    }
  };
  return (
    <>
      <SectionTitle title="Language model"
        hint="Picks which LLM the CFO Buddy uses for chat + agent dispatch."/>

      <Field label="Provider">
        <div style={{ display: "flex", flexDirection: "column", gap: 6 }}>
          {MODEL_PROVIDERS.map(p => {
            const on = values.provider === p.id;
            return (
              <button key={p.id} onClick={() => switchProvider(p.id)}
                style={{
                  display: "flex", alignItems: "center", gap: 10,
                  padding: "10px 13px", borderRadius: 8,
                  background: on ? `${C.primary}14` : C.bg2,
                  border: `1px solid ${on ? C.primary : C.b0}`,
                  cursor: "pointer", textAlign: "left",
                }}>
                <div style={{
                  width: 16, height: 16, borderRadius: "50%",
                  border: `1.5px solid ${on ? C.primary : C.b2}`,
                  background: on ? C.primary : "transparent",
                  flexShrink: 0, boxShadow: on ? `0 0 8px ${C.primary}55` : "none",
                }}/>
                <div style={{ display: "flex", flexDirection: "column" }}>
                  <span style={{ fontSize: 12.5, fontWeight: 600, color: C.heading }}>{p.label}</span>
                  <span style={{ fontFamily: C.fontMono, fontSize: 9, color: C.t3, letterSpacing: ".06em" }}>{p.hint}</span>
                </div>
              </button>
            );
          })}
        </div>
      </Field>

      <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 12 }}>
        <Field label="Model name"
          hint={presets.length ? `Common: ${presets.slice(0, 3).join(", ")}` : null}>
          <Input value={values.name} list="model-presets"
            onChange={e => update("name", e.target.value)}/>
          <datalist id="model-presets">
            {presets.map(p => <option key={p} value={p}/>)}
          </datalist>
        </Field>

        <Field label={`Temperature · ${Number(values.temperature).toFixed(2)}`}
          hint="0 = deterministic · 1 = creative">
          <input type="range" min="0" max="1" step="0.05"
            value={values.temperature}
            onChange={e => update("temperature", parseFloat(e.target.value))}
            style={{ accentColor: C.primary, width: "100%" }}/>
        </Field>

        {values.provider === "ollama" && (
          <Field label="Ollama URL" hint="Local Ollama server address">
            <Input value={values.ollama_url}
              onChange={e => update("ollama_url", e.target.value)}
              placeholder="http://127.0.0.1:11434"/>
          </Field>
        )}

        {values.provider === "bedrock" && (
          <Field label="AWS Region"
            hint="Bedrock model availability varies by region — check the model-access console.">
            <Select value={values.aws_region || "us-east-1"}
              onChange={e => update("aws_region", e.target.value)}
              options={AWS_BEDROCK_REGIONS}/>
          </Field>
        )}
      </div>

      {values.provider === "bedrock" && (
        <div style={{
          padding: "10px 13px", background: C.bg2,
          border: `1px dashed ${C.b1}`, borderRadius: 8,
          fontFamily: C.fontMono, fontSize: 10, color: C.t2, lineHeight: 1.65,
          letterSpacing: ".04em",
        }}>
          <div style={{ color: C.heading, marginBottom: 4 }}>BEDROCK SETUP</div>
          ① Enable <code>{values.name}</code> in the Bedrock <em>Model access</em> console for region <code>{values.aws_region || "us-east-1"}</code><br/>
          ② Provide credentials server-side via <code>AWS_ACCESS_KEY_ID</code> / <code>AWS_SECRET_ACCESS_KEY</code> env vars (preferred) or fill them in the API Keys tab<br/>
          ③ Set <code>LLM_PROVIDER=bedrock</code> and <code>BEDROCK_MODEL_ID={values.name}</code> before launching <code>uvicorn main:app</code>
        </div>
      )}
    </>
  );
}

function KeysTab({ values, update, showKey, setShowKey }) {
  const toggleShow = (k) => setShowKey(s => ({ ...s, [k]: !s[k] }));
  return (
    <>
      <SectionTitle title="API keys"
        hint="Stored only in your browser's localStorage. Never logged or sent anywhere except the chosen provider."/>

      <KeyRow label="Anthropic API key" placeholder="sk-ant-…"
        value={values.anthropic} onChange={v => update("anthropic", v)}
        shown={showKey.anthropic} onToggle={() => toggleShow("anthropic")}/>

      <KeyRow label="OpenAI API key" placeholder="sk-…"
        value={values.openai} onChange={v => update("openai", v)}
        shown={showKey.openai} onToggle={() => toggleShow("openai")}/>

      <SectionTitle title="AWS (for Nova Sonic voice)"
        hint="Backend reads via boto3 credential chain — prefer server-side env vars; these fields are for quick local testing only."/>

      <KeyRow label="AWS_ACCESS_KEY_ID" placeholder="AKIA…"
        value={values.aws_access_key_id}
        onChange={v => update("aws_access_key_id", v)}
        shown={showKey.aws_access_key_id}
        onToggle={() => toggleShow("aws_access_key_id")}/>

      <KeyRow label="AWS_SECRET_ACCESS_KEY" placeholder="40-char secret"
        value={values.aws_secret_access_key}
        onChange={v => update("aws_secret_access_key", v)}
        shown={showKey.aws_secret_access_key}
        onToggle={() => toggleShow("aws_secret_access_key")}/>

      <KeyRow label="AWS_SESSION_TOKEN (optional)" placeholder="STS temporary token, if any"
        value={values.aws_session_token}
        onChange={v => update("aws_session_token", v)}
        shown={showKey.aws_session_token}
        onToggle={() => toggleShow("aws_session_token")}/>

      <div style={{
        padding: "12px 14px", background: C.bg2,
        border: `1px dashed ${C.b1}`, borderRadius: 8,
        fontFamily: C.fontMono, fontSize: 10, color: C.t2, lineHeight: 1.65,
        letterSpacing: ".04em",
      }}>
        ⚠ Keys are written to <code>localStorage[Microsoft-settings-v1]</code>.
        Anyone with browser access can read them. For shared workstations,
        prefer setting keys server-side via env vars and leaving these blank.
        See <code>backend/VOICE.md</code> for the recommended setup.
      </div>
    </>
  );
}

function VoiceTab({ values, update }) {
  return (
    <>
      <SectionTitle title="Voice (AWS Nova Sonic)"
        hint="Real-time voice chat with the CFO Buddy via amazon.nova-sonic-v1:0 over Bedrock bidirectional streaming. Frontend mic + speaker config; backend lives in voice_engine/."/>

      <Field label="Voice mode">
        <div style={{
          display: "flex", alignItems: "center", gap: 11,
          padding: "10px 13px", borderRadius: 8,
          background: C.bg2, border: `1px solid ${C.b0}`,
        }}>
          <div style={{ fontSize: 18, width: 24, textAlign: "center", display: "inline-flex", justifyContent: "center" }}>
            <FluentIcon name="microphone" size={18} />
          </div>
          <div style={{ flex: 1, minWidth: 0 }}>
            <div style={{ fontSize: 13, fontWeight: 600, color: C.heading }}>
              Enable voice
            </div>
            <div style={{
              fontFamily: C.fontMono, fontSize: 9, color: C.t2,
              letterSpacing: ".06em", marginTop: 2,
            }}>
              Shows the mic button in the chat input row. Requires the backend
              voice engine to be running (see <code>VOICE.md</code>).
            </div>
          </div>
          <Toggle on={values.enabled} onChange={() => update("enabled", !values.enabled)}/>
        </div>
      </Field>

      <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 12 }}>
        <Field label="Provider">
          <Select value={values.provider}
            onChange={e => update("provider", e.target.value)}
            options={[
              { value: "nova-sonic", label: "AWS Nova Sonic" },
            ]}/>
        </Field>

        <Field label="Model" hint="Bedrock model ID">
          <Input value={values.model}
            onChange={e => update("model", e.target.value)}
            style={{ fontFamily: C.fontMono, fontSize: 12 }}/>
        </Field>

        <Field label="Voice"
          hint="Nova Sonic voices vary by region — Matthew is the default.">
          <Select value={values.voice_id}
            onChange={e => update("voice_id", e.target.value)}
            options={[
              { value: "matthew",  label: "Matthew (en-US, male)"   },
              { value: "tiffany",  label: "Tiffany (en-US, female)" },
              { value: "amy",      label: "Amy (en-GB, female)"     },
            ]}/>
        </Field>

        <Field label="AWS Region"
          hint="Nova Sonic GA regions include us-east-1, us-west-2.">
          <Select value={values.aws_region}
            onChange={e => update("aws_region", e.target.value)}
            options={[
              "us-east-1", "us-west-2", "eu-west-1", "ap-southeast-1",
              "ap-southeast-2", "ap-northeast-1",
            ]}/>
        </Field>
      </div>

      <Field label="WebSocket URL"
        hint="The frontend voice channel — overrides VITE_VOICE_WS_URL. Use wss:// in production.">
        <Input value={values.ws_url}
          onChange={e => update("ws_url", e.target.value)}
          style={{ fontFamily: C.fontMono, fontSize: 12 }}/>
      </Field>

      <div style={{
        padding: "12px 14px", background: C.bg2,
        border: `1px dashed ${C.b1}`, borderRadius: 8,
        fontFamily: C.fontMono, fontSize: 10, color: C.t2, lineHeight: 1.7,
        letterSpacing: ".04em",
      }}>
        <div style={{ color: C.heading, marginBottom: 4 }}>SETUP CHECKLIST</div>
        ① <code>pip install -r backend/requirements-voice.txt</code><br/>
        ② Set <code>AWS_REGION</code> + access key env vars on the backend host<br/>
        ③ Enable <code>amazon.nova-sonic-v1:0</code> in Bedrock model-access console<br/>
        ④ Restart <code>uvicorn main:app</code> — look for "Voice engine mounted"<br/>
        ⑤ Click the 🎙 button in the chat input row to start a session
      </div>
    </>
  );
}

function KeyRow({ label, placeholder, value, onChange, shown, onToggle }) {
  return (
    <Field label={label}>
      <div style={{ display: "flex", gap: 6 }}>
        <Input
          type={shown ? "text" : "password"}
          value={value}
          onChange={e => onChange(e.target.value)}
          placeholder={placeholder}
          style={{ flex: 1, fontFamily: C.fontMono, fontSize: 12 }}
        />
        <button onClick={onToggle}
          style={{
            width: 40, background: C.bg2, border: `1px solid ${C.b0}`,
            borderRadius: 7, cursor: "pointer", color: C.t2,
            fontFamily: C.fontMono, fontSize: 10,
          }}
          onMouseEnter={e => e.currentTarget.style.borderColor = C.b2}
          onMouseLeave={e => e.currentTarget.style.borderColor = C.b0}>
          {shown ? "HIDE" : "SHOW"}
        </button>
      </div>
    </Field>
  );
}

function AgentsTab({ agents, state, toggle }) {
  return (
    <>
      <SectionTitle title="Agents"
        hint="Enable/disable the agents available in the picker. Disabled agents are excluded from workflows."/>
      <div style={{ display: "flex", flexDirection: "column", gap: 7 }}>
        {agents.map(a => {
          /* default = true unless explicitly false */
          const enabled = state[a.id] !== false;
          return (
            <div key={a.id}
              style={{
                display: "flex", alignItems: "center", gap: 11,
                padding: "10px 13px", borderRadius: 8,
                background: C.bg2,
                border: `1px solid ${C.b0}`,
                borderLeft: `3px solid ${a.color}`,
              }}>
              <span style={{ fontSize: 16, display: "inline-flex", alignItems: "center" }}>{a.icon ? ICON_MAP[a.icon]?.(16) : a.emoji}</span>
              <div style={{ flex: 1, minWidth: 0 }}>
                <div style={{ fontSize: 13, fontWeight: 600, color: C.heading }}>{a.name}</div>
                <div style={{
                  fontFamily: C.fontMono, fontSize: 9, color: C.t2,
                  letterSpacing: ".06em", marginTop: 2,
                  whiteSpace: "nowrap", overflow: "hidden", textOverflow: "ellipsis",
                }}>{a.one_liner}</div>
              </div>
              <Toggle on={enabled} onChange={() => toggle(a.id)}/>
            </div>
          );
        })}
      </div>
    </>
  );
}

function Toggle({ on, onChange }) {
  return (
    <button onClick={onChange}
      role="switch" aria-checked={on}
      style={{
        position: "relative",
        width: 36, height: 20, borderRadius: 20,
        background: on ? C.primary : C.bg3,
        border: `1px solid ${on ? C.primary : C.b1}`,
        cursor: "pointer", flexShrink: 0,
        transition: "all .15s",
      }}>
      <span style={{
        position: "absolute", top: 1, left: on ? 17 : 1,
        width: 16, height: 16, borderRadius: "50%",
        background: on ? "#fff" : C.t2,
        transition: "left .15s",
        boxShadow: "0 1px 3px rgba(0,0,0,.35)",
      }}/>
    </button>
  );
}

function SectionTitle({ title, hint }) {
  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 3, marginBottom: 2 }}>
      <span style={{
        fontFamily: C.fontDisplay, fontSize: 13, fontWeight: 700, color: C.heading,
      }}>{title}</span>
      {hint && (
        <span style={{ fontFamily: C.fontMono, fontSize: 10, color: C.t2, letterSpacing: ".04em" }}>
          {hint}
        </span>
      )}
    </div>
  );
}
