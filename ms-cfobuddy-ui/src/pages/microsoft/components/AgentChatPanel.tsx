// @ts-nocheck
import { useState, useRef, useEffect, useCallback } from "react";
import AgentPicker from "../../../components/agents/AgentPicker";
import AgentReplyCard, { SourcesAccordion } from "../../../components/agents/AgentReplyCard";
import Markdown from "./Markdown";
import useVoiceWebSocket from "../../../components/voice/useVoiceWebSocket";
import useVoiceAudioCapture from "../../../components/voice/useVoiceAudioCapture";
import useVoiceAudioPlayback from "../../../components/voice/useVoiceAudioPlayback";
import { C } from "./theme";

const API = import.meta.env.VITE_API_URL || "http://127.0.0.1:8000";

/* Theme palette — see ./theme.ts (UI_CONTEXT §2 dark, §2A light). */

const INITIAL_MSG = [{
  role: "bot",
  text: "Hi — I'm Microsoft Copilot.\n\nPick agents or a workflow below, then ask anything — runway, unit economics, pricing, risk, allocation. Charts on the dashboard will auto-refresh.",
}];

/* Fallback used if the backend /faqs endpoint isn't reachable. The real
   list is loaded from the server on mount and includes user-added entries. */
const FALLBACK_FAQS = [
  { id: "fallback-0", text: "Pulse the Microsoft group — top risks today",   builtin: true },
  { id: "fallback-1", text: "Test a 10% Copilot price change on M365 Commercial", builtin: true },
  { id: "fallback-2", text: "Show CAC payback by vertical",             builtin: true },
  { id: "fallback-3", text: "Where should I cut burn first?",           builtin: true },
  { id: "fallback-4", text: "Walk me through Q4 runway scenarios",      builtin: true },
];

const FAQ_OPEN_STORAGE_KEY = "cfobuddy.faqs.open";

const VOICE_STATES = {
  IDLE: "idle",
  LISTENING: "listening",
  PROCESSING: "processing",
  SPEAKING: "speaking",
};

/* Tiny SVG glyphs — keep all icons SVG (no emoji, per spec). */
const ICON = {
  bot: (s = 14) => (
    <svg width={s} height={s} viewBox="0 0 16 16" fill="none">
      <rect x="2" y="5" width="12" height="9" rx="2" stroke="currentColor" strokeWidth="1.3"/>
      <path d="M8 3v2M5 5V3M11 5V3" stroke="currentColor" strokeWidth="1.3" strokeLinecap="round"/>
      <circle cx="6" cy="9" r="1" fill="currentColor"/>
      <circle cx="10" cy="9" r="1" fill="currentColor"/>
    </svg>
  ),
  send: (s = 13) => (
    <svg width={s} height={s} viewBox="0 0 16 16" fill="none">
      <path d="M2 8h12M9 3l5 5-5 5" stroke="#fff" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"/>
    </svg>
  ),
  reset: (s = 13) => (
    <svg width={s} height={s} viewBox="0 0 16 16" fill="none">
      <path d="M2.5 8A5.5 5.5 0 1 1 4 12" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round"/>
      <path d="M2.5 12.5V8H7" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round"/>
    </svg>
  ),
  upload: (s = 14) => (
    /* Knowledge-base glyph: stack of two docs with a small `+` badge in
       the top-right. Reads as "add to knowledge base", not "send file". */
    <svg width={s} height={s} viewBox="0 0 16 16" fill="none">
      {/* back document */}
      <path d="M5 2h5.5L13 4.5V11a1 1 0 0 1-1 1H5a1 1 0 0 1-1-1V3a1 1 0 0 1 1-1Z"
            stroke="currentColor" strokeWidth="1.3" strokeLinejoin="round"/>
      <path d="M10.5 2v2.5H13" stroke="currentColor" strokeWidth="1.3" strokeLinejoin="round"/>
      {/* front document, slightly offset */}
      <path d="M3 5h6.5L11 6.5V13a1 1 0 0 1-1 1H3a1 1 0 0 1-1-1V6a1 1 0 0 1 1-1Z"
            stroke="currentColor" strokeWidth="1.3" fill="currentColor" fillOpacity=".08" strokeLinejoin="round"/>
      <path d="M9.5 5v1.5H11" stroke="currentColor" strokeWidth="1.3" strokeLinejoin="round"/>
      {/* `+` badge */}
      <circle cx="12.5" cy="3" r="2.4" fill="currentColor"/>
      <path d="M12.5 1.8v2.4M11.3 3h2.4" stroke="var(--bg2)" strokeWidth="1.1" strokeLinecap="round"/>
    </svg>
  ),
  mic: (s = 14) => (
    <svg width={s} height={s} viewBox="0 0 16 16" fill="none">
      <rect x="6" y="2" width="4" height="8" rx="2" stroke="currentColor" strokeWidth="1.4"/>
      <path d="M3.5 8a4.5 4.5 0 0 0 9 0M8 12.5V15M5.5 15h5" stroke="currentColor" strokeWidth="1.4" strokeLinecap="round"/>
    </svg>
  ),
  micOff: (s = 14) => (
    <svg width={s} height={s} viewBox="0 0 16 16" fill="none">
      <rect x="6" y="2" width="4" height="8" rx="2" stroke="currentColor" strokeWidth="1.4"/>
      <path d="M3.5 8a4.5 4.5 0 0 0 9 0M8 12.5V15M5.5 15h5M2 2l12 12" stroke="currentColor" strokeWidth="1.4" strokeLinecap="round"/>
    </svg>
  ),
  collapse: (s = 14) => (
    <svg width={s} height={s} viewBox="0 0 16 16" fill="none">
      <path d="M6 4l4 4-4 4" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round"/>
    </svg>
  ),
  logout: (s = 14) => (
    <svg width={s} height={s} viewBox="0 0 16 16" fill="none">
      <path d="M10 4V3a1 1 0 0 0-1-1H3a1 1 0 0 0-1 1v10a1 1 0 0 0 1 1h6a1 1 0 0 0 1-1v-1"
            stroke="currentColor" strokeWidth="1.4" strokeLinecap="round"/>
      <path d="M6 8h8m-2-2 2 2-2 2" stroke="currentColor" strokeWidth="1.4" strokeLinecap="round" strokeLinejoin="round"/>
    </svg>
  ),
};

/* UPPERCASE mono label — letter-spacing per UI_CONTEXT §3. */
const labelStyle = (size = 9, color = C.t2) => ({
  fontFamily: C.fontMono, fontSize: size, color,
  letterSpacing: ".12em", textTransform: "uppercase" as const,
});

/* VoteBar — thumbs-up / thumbs-down chip rendered under a bot or agent
   response. Calls POST /feedback once per message; after the first
   click the bar locks to the chosen vote (you can't double-vote, but
   you can read back the saved id for debugging).

   The backend persists the vote and triggers a background LLM critique
   that lands in the `critique_summary` table — surfaced by the
   /critique endpoint. */
function VoteBar({ traceId, agentId, question, response }) {
  const [vote, setVote]       = useState(null);       // "up" | "down" | null
  const [submitting, setSub]  = useState(false);
  const [error, setError]     = useState("");
  const [savedId, setSavedId] = useState("");

  const submit = async (choice) => {
    if (vote || submitting) return;
    setSub(true);
    setError("");
    try {
      const r = await fetch(API + "/feedback", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          vote: choice,
          trace_id: traceId || null,
          agent_id: agentId || null,
          question: question || "",
          response: response || "",
        }),
      });
      if (!r.ok) throw new Error(`HTTP ${r.status}`);
      const d = await r.json();
      setVote(choice);
      setSavedId(d.id || "");
    } catch (e) {
      setError(e?.message || "Could not save vote");
    } finally {
      setSub(false);
    }
  };

  const baseChip = {
    display: "inline-flex", alignItems: "center", justifyContent: "center",
    width: 28, height: 24, borderRadius: 4,
    border: `1px solid ${C.b0}`,
    background: C.bg2,
    cursor: vote ? "default" : "pointer",
    fontSize: 14, lineHeight: 1,
    transition: "background 120ms, border-color 120ms, opacity 120ms",
    opacity: submitting ? 0.5 : 1,
  };
  const activeUp = vote === "up" ? {
    background: "rgba(64, 192, 87, 0.15)",
    borderColor: "rgba(64, 192, 87, 0.55)",
  } : {};
  const activeDown = vote === "down" ? {
    background: "rgba(255, 61, 90, 0.15)",
    borderColor: "rgba(255, 61, 90, 0.55)",
  } : {};

  return (
    <div style={{
      display: "flex", alignItems: "center", gap: 6,
      marginTop: 4, paddingLeft: 2,
    }}>
      <button
        type="button"
        onClick={() => submit("up")}
        disabled={!!vote || submitting}
        title={vote ? "Vote recorded" : "Helpful"}
        aria-label="Vote up"
        style={{ ...baseChip, ...activeUp }}
      >👍</button>
      <button
        type="button"
        onClick={() => submit("down")}
        disabled={!!vote || submitting}
        title={vote ? "Vote recorded" : "Not helpful"}
        aria-label="Vote down"
        style={{ ...baseChip, ...activeDown }}
      >👎</button>
      {vote && (
        <span style={{ ...labelStyle(9, C.t3) }}>
          thanks · feedback saved{savedId ? ` · ${savedId}` : ""}
        </span>
      )}
      {error && (
        <span style={{ ...labelStyle(9, C.red || "#ff3d5a") }}>
          {error}
        </span>
      )}
    </div>
  );
}

/* GuardrailBadge — surfaces an open-source guardrail decision attached
   to a bot/agents message. The backend sets `decision.blocked = true`
   when the input or output was rejected and lists every triggering
   scanner; we colour-code:
     blocked  → red strip + "GUARDRAIL ACTIVATED" header
     warned   → amber strip + "GUARDRAIL WARNING"  header
     redacted → blue strip + "GUARDRAIL REDACTED"  header
   Clicking the chip expands the scanner list so the user can see what
   fired (matches what gets exported to OpenTelemetry). */
function GuardrailBadge({ decision }) {
  const [open, setOpen] = useState(false);
  if (!decision) return null;
  const blocked = !!decision.blocked;
  const stage   = (decision.stage || "input").toLowerCase();
  const isRedact = !blocked && stage === "redacted";
  const accent = blocked ? "#ff3d5a" : isRedact ? "#5dadec" : "#f5b94a";
  const headline = blocked
    ? "GUARDRAIL ACTIVATED"
    : isRedact
    ? "GUARDRAIL · CONTENT REDACTED"
    : "GUARDRAIL WARNING";
  const violations = decision.violations || [];
  return (
    <div
      onClick={() => setOpen(o => !o)}
      style={{
        display: "flex", flexDirection: "column", gap: 6,
        padding: "8px 10px",
        background: `${accent}1a`,
        border: `1px solid ${accent}55`,
        borderLeft: `3px solid ${accent}`,
        borderRadius: 6,
        cursor: "pointer",
        maxWidth: "90%",
      }}
      title="Click to expand"
    >
      <div style={{ display: "flex", alignItems: "center", gap: 8 }}>
        <span style={{ ...labelStyle(9, accent), fontWeight: 700 }}>
          {headline}
        </span>
        <span style={{ ...labelStyle(9, C.t3) }}>
          stage · {stage}
        </span>
        {typeof decision.risk_score === "number" && (
          <span style={{ ...labelStyle(9, C.t3) }}>
            risk · {decision.risk_score.toFixed(2)}
          </span>
        )}
        <span style={{ marginLeft: "auto", ...labelStyle(9, C.t3) }}>
          {open ? "▾" : "▸"}
        </span>
      </div>
      {decision.message && (
        <div style={{
          fontSize: 11.5, color: C.t1, lineHeight: 1.5,
          fontFamily: C.fontUi,
        }}>{decision.message}</div>
      )}
      {open && violations.length > 0 && (
        <ul style={{
          margin: 0, padding: "0 0 0 16px",
          fontSize: 11.5, color: C.t1, lineHeight: 1.55,
          display: "flex", flexDirection: "column", gap: 2,
        }}>
          {violations.map((v, i) => (
            <li key={i} style={{ wordBreak: "break-word" }}>
              <span style={{
                fontFamily: C.fontMono, color: accent, fontSize: 11,
              }}>{v.scanner}</span>
              <span style={{ color: C.t3 }}> · sev {Number(v.severity).toFixed(2)}</span>
              {v.message ? <> — {v.message}</> : null}
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

export default function AgentChatPanel({
  model = "llama3.2:3b",
  connStatus = "online",
  onMetrics,
  selectedAgents,
  onAgentsChange,
  onCollapse,
  onLogout,
  userName,
  injectedMessage,
}) {
  const [messages,    setMessages]    = useState(INITIAL_MSG);
  const [input,       setInput]       = useState("");
  const [busy,        setBusy]        = useState(false);
  const [liveSteps,   setLiveSteps]   = useState([]);
  // Active workflow id (set by AgentPicker when the user picks a preset).
  // Passed to /chat so the backend routes through the LangGraph runner
  // instead of the parallel multi-agent loop.
  const [activeWorkflowId, setActiveWorkflowId] = useState("");
  const [uploadState, setUploadState] = useState(null);
  const [uploadName,  setUploadName]  = useState("");
  const [voiceState,  setVoiceState]  = useState(VOICE_STATES.IDLE);
  const [voiceError,  setVoiceError]  = useState("");
  const [voiceDetailOpen, setVoiceDetailOpen] = useState(false);
  /* FAQ panel: list comes from /faqs (persisted); open/closed persists in
     localStorage so the user's preference survives reload. */
  const [faqs, setFaqs] = useState(FALLBACK_FAQS);
  const [faqOpen, setFaqOpen] = useState(() => {
    try { return localStorage.getItem(FAQ_OPEN_STORAGE_KEY) === "1"; }
    catch { return false; }
  });
  const [newFaqText, setNewFaqText] = useState("");
  const [faqBusy, setFaqBusy] = useState(false);
  const [faqError, setFaqError] = useState("");
  const fileInputRef = useRef(null);
  const msgsRef = useRef(null);
  const lastInjectedIdRef = useRef(null);
  const pendingInjectedTextRef = useRef(null);
  const inputRef = useRef(null);

  // Auto-resize the chat textarea as the user types. Single-line input
  // keeps the compact 1-row height (~38px). The moment content wraps to
  // a second line, the box doubles to fit and continues to grow line by
  // line up to the maxHeight set inline (120px ≈ 5 lines). Toggling on
  // `input` is enough because empty/cleared state resets scrollHeight.
  useEffect(() => {
    const el = inputRef.current;
    if (!el) return;
    el.style.height = "auto";
    const next = Math.min(el.scrollHeight, 120);
    el.style.height = next + "px";
  }, [input]);

  useEffect(() => {
    if (!busy && liveSteps.length > 0) {
      const t = setTimeout(() => setLiveSteps([]), 2000);
      return () => clearTimeout(t);
    }
  }, [busy, liveSteps.length]);

  // Live polling for steps
  useEffect(() => {
    if (!busy) return;

    const SHOW_KINDS = new Set(["rag_start", "tool_start", "tool_call", "llm_start", "agent_start", "note"]);
    const TOOL_LABELS = {
      search_knowledge_base: "knowledge-base retrieve",
      cash_pulse:            "Cash Pulse",
      cash_forecast:         "Cash Forecast",
      scenario_model:        "Scenario Model",
      compute_tripwires:     "Tripwires",
      risk_scan:             "Risk Scan",
      allocate_budget:       "Capital Allocation",
      stress_test:           "Stress Test",
      unit_economics:        "Unit Economics",
      discount_impact:       "Discount Impact",
      ops_signals:           "Ops Signals",
      qoq_growth:            "QoQ Growth %",
      growth_metrics:        "LTV & CAC Formulas",
    };

    const poll = async () => {
      try {
        const r = await fetch(API + "/sessions");
        if (!r.ok) return;
        const d = await r.json();
        const target = d.sessions?.find(s => s.ended_at === null)
                    || (d.sessions?.length > 0 ? d.sessions[0] : null);
        
        if (target) {
          const rr = await fetch(`${API}/sessions/${target.id}`);
          if (!rr.ok) return;
          const full = await rr.json();
          if (full.events && full.events.length > 0) {
            const steps = [];
            const seen = new Set();
            for (const e of full.events) {
              if (!SHOW_KINDS.has(e.kind)) continue;
              let friendlyLabel = e.label;
              if ((e.kind === "tool_start" || e.kind === "tool_call") && TOOL_LABELS[e.label]) {
                friendlyLabel = TOOL_LABELS[e.label];
              }
              if (seen.has(friendlyLabel)) continue;
              seen.add(friendlyLabel);
              let icon = "⏳";
              if (e.kind === "rag_start") icon = "📚";
              else if (e.kind === "tool_start" || e.kind === "tool_call") icon = "🔧";
              else if (e.kind === "llm_start") icon = "🤖";
              else if (e.kind === "agent_start") icon = "🧠";
              else if (e.kind === "note") icon = "📝";
              steps.push({ icon, label: friendlyLabel, kind: e.kind });
            }
            setLiveSteps(current => {
              if (steps.length === 0) return current;
              // Only show the LATEST step (replacing previous)
              const latestStep = steps[steps.length - 1];
              if (current.length === 1 && current[0].label === latestStep.label) return current;
              return [latestStep];
            });
          }
        }
      } catch (e) {
        // ignore
      }
    };

    poll(); // Instant poll on start
    const interval = setInterval(poll, 100); // Super fast polling for "sudden" feel

    return () => clearInterval(interval);
  }, [busy]);



  const { initPlayback, handleAudioResponse, stopPlayback } = useVoiceAudioPlayback();

  const appendVoiceMessage = useCallback((role, text) => {
    if (!text) return;
    setMessages((current) => [...current, { role: role === "user" ? "user" : "bot", text }]);
  }, []);

  const { isConnected, connect, disconnect, sendJSON, sendBinary } = useVoiceWebSocket({
    onState: (value) => setVoiceState(value),
    onTranscript: (role, text) => appendVoiceMessage(role, text),
    onAudio: (data) => handleAudioResponse(data),
    onError: (message) => setVoiceError(message),
    onTurnEnd: () => setVoiceState(VOICE_STATES.IDLE),
  });

  const { startMicrophone, stopMicrophone } = useVoiceAudioCapture(
    (pcmBuffer) => sendBinary(pcmBuffer),
    () => {
      if (voiceState === VOICE_STATES.SPEAKING) {
        stopPlayback();
        setVoiceState(VOICE_STATES.LISTENING);
        sendJSON({ type: "interrupt" });
      }
    },
    () => {
      if (voiceState === VOICE_STATES.LISTENING) {
        setVoiceState(VOICE_STATES.PROCESSING);
        sendJSON({ type: "turn_complete" });
      }
    },
    (message) => setVoiceError(message),
  );

  const startVoiceSession = useCallback(async () => {
    setVoiceError("");
    initPlayback();
    const started = await startMicrophone();
    if (!started) {
      setVoiceState(VOICE_STATES.IDLE);
      return;
    }
    sendJSON({ type: "session_start", token: "" });
    setVoiceState(VOICE_STATES.LISTENING);
  }, [initPlayback, sendJSON, startMicrophone]);

  const stopVoiceSession = useCallback(() => {
    sendJSON({ type: "session_stop" });
    stopMicrophone();
    stopPlayback();
    setVoiceState(VOICE_STATES.IDLE);
  }, [sendJSON, stopMicrophone, stopPlayback]);

  useEffect(() => {
    if (msgsRef.current) msgsRef.current.scrollTop = msgsRef.current.scrollHeight;
  }, [messages, busy]);

  useEffect(() => {
    connect();
    return () => {
      stopVoiceSession();
      disconnect();
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  /* Load FAQ list once on mount. Fallback list already in state, so the UI
     stays usable even if the backend is offline. */
  useEffect(() => {
    let alive = true;
    fetch(API + "/faqs")
      .then(r => r.ok ? r.json() : null)
      .then(d => { if (alive && Array.isArray(d?.faqs) && d.faqs.length) setFaqs(d.faqs); })
      .catch(() => {});
    return () => { alive = false; };
  }, []);

  /* Persist the open/closed preference so the user gets the same state on
     reload. We toggle it from the FAQ header chevron. */
  useEffect(() => {
    try { localStorage.setItem(FAQ_OPEN_STORAGE_KEY, faqOpen ? "1" : "0"); }
    catch {}
  }, [faqOpen]);

  const addFaq = useCallback(async () => {
    const text = newFaqText.trim();
    if (!text || faqBusy) return;
    setFaqBusy(true);
    setFaqError("");
    try {
      const r = await fetch(API + "/faqs", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ text }),
      });
      if (r.ok) {
        const d = await r.json();
        if (Array.isArray(d?.faqs)) setFaqs(d.faqs);
        setNewFaqText("");
      } else {
        const err = await r.json().catch(() => ({ detail: r.statusText }));
        setFaqError(typeof err.detail === "string" ? err.detail : "Could not save FAQ");
      }
    } catch {
      setFaqError("Cannot reach backend");
    } finally {
      setFaqBusy(false);
    }
  }, [newFaqText, faqBusy]);

  const deleteFaq = useCallback(async (id) => {
    if (!id || faqBusy) return;
    setFaqBusy(true);
    setFaqError("");
    try {
      const r = await fetch(API + `/faqs/${encodeURIComponent(id)}`, { method: "DELETE" });
      if (r.ok) {
        const d = await r.json();
        if (Array.isArray(d?.faqs)) setFaqs(d.faqs);
      } else {
        const err = await r.json().catch(() => ({ detail: r.statusText }));
        setFaqError(typeof err.detail === "string" ? err.detail : "Could not delete FAQ");
      }
    } catch {
      setFaqError("Cannot reach backend");
    } finally {
      setFaqBusy(false);
    }
  }, [faqBusy]);

  const fetchTraceSteps = useCallback(async (traceId) => {
    if (!traceId) return;
    try {
      const SHOW_KINDS = new Set(["rag_start", "tool_start", "tool_call", "llm_start", "agent_start", "note"]);
      const TOOL_LABELS = {
        search_knowledge_base: "knowledge-base retrieve",
        cash_pulse:            "Cash Pulse",
        cash_forecast:         "Cash Forecast",
        scenario_model:        "Scenario Model",
        compute_tripwires:     "Tripwires",
        risk_scan:             "Risk Scan",
        allocate_budget:       "Capital Allocation",
        stress_test:           "Stress Test",
        unit_economics:        "Unit Economics",
        discount_impact:       "Discount Impact",
        ops_signals:           "Ops Signals",
        qoq_growth:            "QoQ Growth %",
        growth_metrics:        "LTV & CAC Formulas",
      };

      const rr = await fetch(`${API}/sessions/${traceId}`);
      if (!rr.ok) return;
      const full = await rr.json();
      if (full.events && full.events.length > 0) {
        const allSteps = [];
        const seen = new Set();
        for (const e of full.events) {
          if (!SHOW_KINDS.has(e.kind)) continue;
          
          let friendlyLabel = e.label;
          if ((e.kind === "tool_start" || e.kind === "tool_call") && TOOL_LABELS[e.label]) {
            friendlyLabel = TOOL_LABELS[e.label];
          }

          if (seen.has(friendlyLabel)) continue;
          seen.add(friendlyLabel);
          let icon = "⏳";
          if (e.kind === "rag_start") icon = "📚";
          else if (e.kind === "tool_start" || e.kind === "tool_call") icon = "🔧";
          else if (e.kind === "llm_start") icon = "🤖";
          else if (e.kind === "agent_start") icon = "🧠";
          else if (e.kind === "note") icon = "📝";
          allSteps.push({ icon, label: friendlyLabel, kind: e.kind });
        }
        
        // Animate fast, replacing the previous step one by one
        for (const step of allSteps) {
          setLiveSteps([step]);
          await new Promise(resolve => setTimeout(resolve, 80)); // 350ms -> 80ms (much faster)
        }
      }
    } catch { /* ignore */ }
  }, []);

  const send = useCallback(async (text, workflowIdOverride, agentsOverride) => {
    const txt = (text ?? input).trim();
    if (!txt || busy) return;
    setInput("");
    setMessages(m => [...m, { role: "user", text: txt }]);
    setBusy(true);
    try {
      const activeAgents = agentsOverride !== undefined ? agentsOverride : (selectedAgents?.length ? selectedAgents : undefined);
      const activeWf = workflowIdOverride !== undefined ? workflowIdOverride : activeWorkflowId;
      const r = await fetch(API + "/chat", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          message: txt,
          agents: activeAgents?.length ? activeAgents : undefined,
          workflow_id: activeWf || undefined,
        }),
      });
      if (r.ok) {
        const d = await r.json();

        // Trigger trace animation in background, don't block the actual response
        if (d.trace_id) fetchTraceSteps(d.trace_id);

        if (d.responses && d.responses.length > 0) {
          setMessages(m => [...m, {
            role: "agents",
            replies: d.responses,
            guardrail: d.guardrail || null,
            traceId: d.trace_id || null,
            question: txt,
          }]);
        } else {
          setMessages(m => [...m, {
            role: "bot",
            text: d.response || "(no response)",
            sources: d.sources || [],
            guardrail: d.guardrail || null,
            traceId: d.trace_id || null,
            question: txt,
          }]);
        }
        if (d.metrics && onMetrics) onMetrics(d.metrics);
      } else {
        setMessages(m => [...m, { role: "bot", text: `Server error: ${r.status}` }]);
      }
    } catch {
      setMessages(m => [...m, { role: "bot", text: "Cannot connect to backend server." }]);
    } finally {
      setBusy(false);
    }
  }, [input, busy, onMetrics, selectedAgents, activeWorkflowId, fetchTraceSteps]);

  /* End Session — runs the critique agent over the full transcript and
     appends a "session-critique" message to the thread so the user can
     see what worked, what missed, and what to improve next time. Skips
     the per-reply 👍/👎 vote path entirely. The backend persists the
     critique into critique_summary AND mirrors it to agent-data-log,
     so the Logger tab will also pick it up. */
  const endSession = useCallback(async () => {
    if (busy) return;
    // Pair each user question with the assistant reply that immediately
    // follows it. We walk the messages array once; "user" rows open a
    // turn, the next "bot" / "agents" row closes it.
    const turns = [];
    let openQuestion = null;
    for (const m of messages) {
      if (m.role === "user") {
        openQuestion = m.text;
        continue;
      }
      if (openQuestion == null) continue;
      if (m.role === "bot") {
        turns.push({
          trace_id: m.traceId || null,
          agent_id: null,
          question: openQuestion,
          response: m.text || "",
        });
        openQuestion = null;
      } else if (m.role === "agents" && Array.isArray(m.replies)) {
        // Multi-agent reply — collapse the replies into one block so
        // the critique sees the full assistant turn the user saw.
        const joined = m.replies
          .map(r => `[${r.agent_name || r.agent_id || "agent"}] ${r.response || ""}`)
          .join("\n\n");
        const primaryAgent = m.replies[0]?.agent_id || m.replies[0]?.agent_name || null;
        turns.push({
          trace_id: m.traceId || null,
          agent_id: primaryAgent,
          question: openQuestion,
          response: joined,
        });
        openQuestion = null;
      }
    }

    if (turns.length === 0) {
      setMessages(m => [...m, {
        role: "session-critique",
        empty: true,
      }]);
      return;
    }

    setBusy(true);
    try {
      const r = await fetch(API + "/critique/end-session", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ turns }),
      });
      if (!r.ok) {
        const err = await r.json().catch(() => ({ detail: r.statusText }));
        setMessages(m => [...m, {
          role: "session-critique",
          error: `Critique error: ${err.detail || r.status}`,
        }]);
        return;
      }
      const d = await r.json();
      setMessages(m => [...m, {
        role: "session-critique",
        summary: d.summary || {},
        id:        d.id || null,
        traceId:   d.trace_id || null,
        agentId:   d.agent_id || null,
        turnCount: d.turn_count ?? turns.length,
        model:     d.model || null,
      }]);
    } catch (e) {
      setMessages(m => [...m, {
        role: "session-critique",
        error: "Cannot connect to backend server.",
      }]);
    } finally {
      setBusy(false);
    }
  }, [busy, messages]);

  /* External injection: allows other UI (e.g., CEO modal) to push context into
     the chat thread and open the sidebar. We queue while busy to avoid dropping. */
  useEffect(() => {
    const id = injectedMessage?.id;
    const txt = injectedMessage?.text;
    if (!id || !txt) return;
    if (id === lastInjectedIdRef.current) return;
    lastInjectedIdRef.current = id;

    if (injectedMessage.autoType) {
      // Instant injection now to avoid delay, but preserving the input visual
      setInput(txt);
      if (injectedMessage.workflowId !== undefined) {
        setActiveWorkflowId(injectedMessage.workflowId);
      }
      if (injectedMessage.agents !== undefined) {
        onAgentsChange(injectedMessage.agents);
      }
      if (injectedMessage.autoSend) {
        // Immediate send with specific workflow override
        send(txt, injectedMessage.workflowId, injectedMessage.agents);
      }
    } else {
      if (injectedMessage.workflowId !== undefined) {
        setActiveWorkflowId(injectedMessage.workflowId);
      }
      if (injectedMessage.agents !== undefined) {
        onAgentsChange(injectedMessage.agents);
      }
      pendingInjectedTextRef.current = { text: txt, workflowId: injectedMessage.workflowId, agents: injectedMessage.agents };
    }
  }, [injectedMessage, send, onAgentsChange]);

  useEffect(() => {
    if (busy) return;
    const item = pendingInjectedTextRef.current;
    if (!item) return;
    pendingInjectedTextRef.current = null;
    send(item.text, item.workflowId, item.agents);
  }, [busy, send]);

  const handleUpload = useCallback(async (e) => {
    const file = e.target.files?.[0];
    if (!file) return;
    e.target.value = "";
    setUploadName(file.name);
    setUploadState("uploading");
    setMessages(m => [...m, { role: "user", text: `Uploaded: ${file.name}` }]);
    setBusy(true);
    try {
      const form = new FormData();
      form.append("file", file);
      const r = await fetch(API + "/upload", { method: "POST", body: form });
      if (r.ok) {
        const d = await r.json();
        setMessages(m => [...m, { role: "bot", text: d.response || "(no response)" }]);
        if (d.metrics && onMetrics) onMetrics(d.metrics);
        setUploadState("done");
      } else {
        const err = await r.json().catch(() => ({ detail: r.statusText }));
        setMessages(m => [...m, { role: "bot", text: `Upload error: ${err.detail || r.status}` }]);
        setUploadState("error");
      }
    } catch {
      setMessages(m => [...m, { role: "bot", text: "Cannot connect to backend server." }]);
      setUploadState("error");
    } finally {
      setBusy(false);
      setTimeout(() => setUploadState(null), 3000);
    }
  }, [onMetrics]);

  const reset = async () => {
    try {
      await fetch(API + "/chat", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ message: "", reset: true }),
      });
    } catch {}
    setMessages([{ role: "bot", text: "Conversation reset. What would you like to explore?" }]);
    if (onMetrics) onMetrics(null);
  };

  const onKey = (e) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      send();
    }
  };

  const voiceActive = voiceState !== VOICE_STATES.IDLE;
  /* Voice has a problem if there's an explicit error, or the WS hasn't
     connected while we're sitting idle — surface this via the VOICE pill,
     not as a duplicate inline banner. */
  const voiceHasIssue = !!voiceError || (!isConnected && !voiceActive);
  const voiceIssueText = voiceError
    || (!isConnected ? "Voice backend not reachable. Start the websocket server to enable voice." : "");

  const voiceColor =
    voiceHasIssue ? C.red
    : voiceState === VOICE_STATES.LISTENING ? C.primary
    : voiceState === VOICE_STATES.SPEAKING ? C.green
    : voiceState === VOICE_STATES.PROCESSING ? C.amber
    : C.t2;
  const voiceLabel =
    voiceHasIssue ? "VOICE OFFLINE"
    : voiceState === VOICE_STATES.LISTENING ? "LISTENING"
    : voiceState === VOICE_STATES.SPEAKING ? "SPEAKING"
    : voiceState === VOICE_STATES.PROCESSING ? "PROCESSING"
    : "VOICE";

  /* Reusable icon-button — matches nav-bar pattern (UI_CONTEXT §7). */
  const iconBtn = ({ active = false, onClick, title, accent = null, children, disabled = false }) => (
    <button
      onClick={onClick} title={title} disabled={disabled}
      style={{
        width: 36, height: 36, borderRadius: 8, flexShrink: 0,
        display: "flex", alignItems: "center", justifyContent: "center",
        background: active ? `${accent || C.primary}18`
                            : disabled ? C.bg3 : "transparent",
        border: `1px solid ${active ? `${accent || C.primary}55` : C.b0}`,
        color: active ? (accent || C.primary) : C.t2,
        cursor: disabled ? "default" : "pointer",
        transition: "all .15s",
      }}
      onMouseEnter={(e) => {
        if (disabled || active) return;
        e.currentTarget.style.borderColor = C.b2;
        e.currentTarget.style.color = C.t1;
      }}
      onMouseLeave={(e) => {
        if (disabled || active) return;
        e.currentTarget.style.borderColor = C.b0;
        e.currentTarget.style.color = C.t2;
      }}
    >
      {children}
    </button>
  );

  return (
    <div style={{
      display: "flex", flexDirection: "column",
      height: "100%", minHeight: 0, overflow: "hidden",
      background: C.bg1, borderLeft: `1px solid ${C.b0}`,
    }}>
      {/* HEADER — 56px nav-style per UI_CONTEXT §7 */}
      <div style={{
        height: 56, padding: "0 16px",
        borderBottom: `1px solid ${C.b0}`, background: C.bg1,
        display: "flex", alignItems: "center", gap: 10, flexShrink: 0,
      }}>
        <div style={{
          width: 32, height: 32, borderRadius: 8, background: "transparent",
          display: "flex", alignItems: "center", justifyContent: "center",
        }}>
          <svg width="20" height="20" viewBox="0 0 24 24" xmlns="http://www.w3.org/2000/svg">
            <rect x="2" y="2" width="9" height="9" fill="#f25022"/>
            <rect x="13" y="2" width="9" height="9" fill="#7fba00"/>
            <rect x="2" y="13" width="9" height="9" fill="#00a4ef"/>
            <rect x="13" y="13" width="9" height="9" fill="#ffb900"/>
          </svg>
        </div>
        <div style={{ display: "flex", flexDirection: "column", lineHeight: 1.1 }}>
          <span style={{
            fontFamily: C.fontUi, fontSize: 14, fontWeight: 800,
            color: C.heading, letterSpacing: "-.01em",
          }}>
            Microsoft <span style={{ color: C.primary }}>Copilot</span>
          </span>
          <span style={{ ...labelStyle(8, C.t3), marginTop: 2 }}>
            {userName ? userName.toUpperCase() : "FINANCE AI AGENT"}
          </span>
        </div>

        <span style={{ marginLeft: "auto", ...labelStyle(9, C.t3) }}>{model}</span>

        {/* End Session — triggers a session-level critique without
            requiring per-message 👍/👎 votes. Disabled while a chat
            turn is in flight to avoid racing the LLM. */}
        <button
          onClick={endSession}
          disabled={busy}
          title="End session — generate critique"
          style={{
            height: 28, padding: "0 10px", borderRadius: 6,
            background: busy ? "transparent" : `${C.primary}18`,
            border: `1px solid ${busy ? C.b0 : C.primary}55`,
            cursor: busy ? "not-allowed" : "pointer",
            color: busy ? C.t3 : C.primary,
            fontFamily: C.fontMono, fontSize: 10, letterSpacing: ".08em",
            fontWeight: 700,
            opacity: busy ? 0.55 : 1,
          }}
          onMouseEnter={e => {
            if (busy) return;
            e.currentTarget.style.background = `${C.primary}30`;
          }}
          onMouseLeave={e => {
            if (busy) return;
            e.currentTarget.style.background = `${C.primary}18`;
          }}>
          END SESSION
        </button>

        {onLogout && (
          <button onClick={onLogout} title="Logout"
            style={{
              width: 28, height: 28, borderRadius: 6, background: "transparent",
              border: `1px solid ${C.b0}`, cursor: "pointer", color: C.t2,
              display: "flex", alignItems: "center", justifyContent: "center",
            }}
            onMouseEnter={e => { e.currentTarget.style.borderColor = C.b2; e.currentTarget.style.color = C.t1; }}
            onMouseLeave={e => { e.currentTarget.style.borderColor = C.b0; e.currentTarget.style.color = C.t2; }}>
            {ICON.logout(13)}
          </button>
        )}
        {onCollapse && (
          <button onClick={onCollapse} title="Collapse chat"
            style={{
              width: 28, height: 28, borderRadius: 6, background: "transparent",
              border: `1px solid ${C.b0}`, cursor: "pointer", color: C.t2,
              display: "flex", alignItems: "center", justifyContent: "center",
            }}
            onMouseEnter={e => { e.currentTarget.style.borderColor = C.b2; e.currentTarget.style.color = C.t1; }}
            onMouseLeave={e => { e.currentTarget.style.borderColor = C.b0; e.currentTarget.style.color = C.t2; }}>
            {ICON.collapse(13)}
          </button>
        )}
      </div>

      {/* STATUS STRIP — LIVE badge + voice pill, per UI_CONTEXT §7 LIVE pattern */}
      <div style={{
        display: "flex", alignItems: "center", gap: 8,
        padding: "8px 16px", background: C.bg1,
        borderBottom: `1px solid ${C.b0}`, flexShrink: 0,
      }}>
        <div style={{
          display: "flex", alignItems: "center", gap: 6,
          padding: "4px 10px", borderRadius: 20,
          background: `${C.primary}18`, border: `1px solid ${C.primary}33`,
        }}>
          <div style={{
            width: 6, height: 6, borderRadius: "50%", background: C.primary,
            animation: "pulse 2s ease-in-out infinite",
          }}/>
          <span style={labelStyle(9, C.primary)}>LIVE</span>
        </div>


        <span style={{ marginLeft: "auto", ...labelStyle(8, connStatus === "online" ? C.green : C.red) }}>
          {connStatus === "online" ? "● BACKEND ONLINE" : connStatus === "offline" ? "● BACKEND OFFLINE" : "● CONNECTING"}
        </span>
      </div>

      {/* MESSAGES — `minHeight: 0` is required for `overflowY: auto` to
          actually scroll inside a flex column (default min-height is auto,
          which equals the content's intrinsic min-size and blocks shrinking). */}
      <div ref={msgsRef} style={{
        flex: 1, minHeight: 0,
        overflowY: "auto", padding: "16px 14px",
        display: "flex", flexDirection: "column", gap: 10,
      }}>
        {messages.map((msg, i) => {
          if (msg.role === "session-critique") {
            const s = msg.summary || {};
            return (
              <div key={i} style={{
                alignSelf: "stretch",
                background: C.bg2,
                border: `1px solid ${C.b0}`,
                borderLeft: `3px solid ${C.primary}`,
                borderRadius: 8,
                padding: "12px 14px",
                display: "flex", flexDirection: "column", gap: 8,
                fontFamily: C.fontUi,
              }}>
                <div style={{
                  display: "flex", alignItems: "center", gap: 8,
                  fontFamily: C.fontMono, fontSize: 9, color: C.primary,
                  letterSpacing: ".12em", textTransform: "uppercase",
                }}>
                  <span>Session Critique</span>
                  {msg.turnCount != null && (
                    <span style={{ color: C.t3 }}>· {msg.turnCount} turn{msg.turnCount === 1 ? "" : "s"}</span>
                  )}
                  {msg.id && (
                    <span style={{ color: C.t3 }} title={msg.id}>
                      · {String(msg.id).slice(0, 16)}…
                    </span>
                  )}
                </div>

                {msg.empty && (
                  <div style={{ fontSize: 12.5, color: C.t2, lineHeight: 1.55 }}>
                    Nothing to critique yet — ask a question first, then end the session.
                  </div>
                )}
                {msg.error && (
                  <div style={{ fontSize: 12.5, color: "#FF3D5A", lineHeight: 1.55 }}>
                    {msg.error}
                  </div>
                )}

                {!msg.empty && !msg.error && (
                  <>
                    <div style={{
                      fontFamily: C.fontMono, fontSize: 9, color: C.t3,
                      letterSpacing: ".1em", textTransform: "uppercase",
                      paddingTop: 2,
                    }}>Feedback stored</div>
                    {s.what_worked && (
                      <div style={{ fontSize: 12.5, color: C.t1, lineHeight: 1.55 }}>
                        <span style={{
                          color: C.primary, fontFamily: C.fontMono, fontSize: 10,
                          marginRight: 6, letterSpacing: ".06em",
                        }}>WORKED</span>
                        {s.what_worked}
                      </div>
                    )}
                    {s.what_missed && (
                      <div style={{ fontSize: 12.5, color: C.t1, lineHeight: 1.55 }}>
                        <span style={{
                          color: "#FFB020", fontFamily: C.fontMono, fontSize: 10,
                          marginRight: 6, letterSpacing: ".06em",
                        }}>MISSED</span>
                        {s.what_missed}
                      </div>
                    )}
                    {s.lesson && (
                      <div style={{ fontSize: 12.5, color: C.t1, lineHeight: 1.55 }}>
                        <span style={{
                          color: "#1a6ee8", fontFamily: C.fontMono, fontSize: 10,
                          marginRight: 6, letterSpacing: ".06em",
                        }}>LESSON</span>
                        {s.lesson}
                      </div>
                    )}

                    <div style={{
                      fontFamily: C.fontMono, fontSize: 9, color: C.t3,
                      letterSpacing: ".1em", textTransform: "uppercase",
                      paddingTop: 6,
                    }}>What can be done better</div>
                    <div style={{
                      fontSize: 12.5, color: C.t0, lineHeight: 1.6,
                      background: C.bg1, border: `1px solid ${C.b0}`,
                      borderRadius: 6, padding: "8px 10px",
                    }}>
                      {s.could_do_better || "—"}
                    </div>

                    {msg.model && (
                      <div style={{
                        fontFamily: C.fontMono, fontSize: 9, color: C.t3,
                        letterSpacing: ".06em", marginTop: 2,
                      }}>
                        model · {msg.model}
                        {msg.traceId ? ` · trace ${String(msg.traceId).slice(0, 8)}` : ""}
                      </div>
                    )}
                  </>
                )}
              </div>
            );
          }
          if (msg.role === "agents") {
            return (
              <div key={i} style={{ display: "flex", flexDirection: "column", gap: 8 }}>
                {msg.guardrail && <GuardrailBadge decision={msg.guardrail}/>}
                {msg.replies.map((reply, j) => (
                  <div key={`${i}-${j}`} style={{
                    display: "flex", flexDirection: "column", gap: 4,
                  }}>
                    <AgentReplyCard reply={reply} traceId={msg.traceId}/>
                    <VoteBar
                      traceId={msg.traceId}
                      agentId={reply.agent_id || reply.agent_name}
                      question={msg.question}
                      response={reply.response || ""}
                    />
                  </div>
                ))}
              </div>
            );
          }
          const isUser = msg.role === "user";
          // Skip the vote bar on the seed greeting / system messages that
          // weren't generated for a specific user question.
          const showVote = !isUser
            && msg.role === "bot"
            && msg.traceId
            && msg.question;
          return (
            <div key={i} style={{
              display: "flex", flexDirection: "column", maxWidth: "90%",
              alignSelf: isUser ? "flex-end" : "flex-start",
              gap: 6,
            }}>
              {!isUser && (
                <span style={{ ...labelStyle(8, C.t3), marginBottom: 4, paddingLeft: 2 }}>
                  MICROSOFT COPILOT
                </span>
              )}
              {!isUser && msg.guardrail && <GuardrailBadge decision={msg.guardrail}/>}
              <div style={{
                padding: "10px 13px", fontSize: 13, lineHeight: 1.65,
                whiteSpace: isUser ? "pre-wrap" : "normal",
                wordBreak: "break-word",
                background: isUser ? C.bg3 : C.bg2,
                border: `1px solid ${isUser ? C.b1 : C.b0}`,
                borderLeft: isUser ? `1px solid ${C.b1}` : `2px solid ${C.primary}`,
                borderRadius: isUser ? "10px 10px 2px 10px" : "2px 10px 10px 10px",
                color: C.t0, fontFamily: C.fontUi,
              }}>
                {isUser ? msg.text : <Markdown text={msg.text}/>}
              </div>
              {!isUser && msg.sources && msg.sources.length > 0 && (
                <SourcesAccordion sources={msg.sources}/>
              )}
              {showVote && (
                <VoteBar
                  traceId={msg.traceId}
                  agentId={null}
                  question={msg.question}
                  response={msg.text}
                />
              )}
            </div>
          );
        })}
        {(busy || liveSteps.length > 0) && (
          <div style={{
            display: "flex", flexDirection: "column", gap: 2,
            padding: "12px 16px", background: "rgba(0,177,79,.06)",
            border: `1px solid ${C.primary}33`, 
            borderLeft: `3px solid ${C.primary}`,
            borderRadius: "4px 12px 12px 12px", 
            alignSelf: "flex-start",
            minWidth: 220,
            margin: "8px 0",
            boxShadow: "0 4px 15px rgba(0,0,0,.1)",
          }}>
            <div style={{ ...labelStyle(8, C.primary), marginBottom: 4, fontWeight: 800 }}>
               Agent Thought Process
            </div>
            {liveSteps.length > 0 ? (
              liveSteps.map((step, i) => {
                const isLast = i === liveSteps.length - 1;
                const done = !busy || !isLast;
                return (
                  <div key={`${step.kind}-${step.label}-${i}`} style={{
                    display: "flex", alignItems: "center", gap: 8,
                    padding: "3px 0",
                    fontFamily: C.fontMono, fontSize: 10.5,
                    opacity: done ? 0.8 : 1,
                  }}>
                    <span style={{ fontSize: 13, marginRight: 2, color: done ? C.primary : "inherit" }}>{done ? "✓" : step.icon}</span>
                    <span style={{
                      color: done ? C.t2 : C.primary,
                      fontWeight: done ? 500 : 700,
                      letterSpacing: ".02em"
                    }}>{step.label}</span>
                    {!done && isLast && (
                      <span style={{ display: "flex", gap: 3, marginLeft: 8, marginTop: 1 }}>
                        <span className="typ-dot"/><span className="typ-dot"/><span className="typ-dot"/>
                      </span>
                    )}
                  </div>
                );
              })
            ) : (
              <><span className="typ-dot"/><span className="typ-dot"/><span className="typ-dot"/></>
            )}
          </div>
        )}
      </div>

      {/* FOOTER — banners + agent picker + input row.
          Anchored at the bottom with `flexShrink: 0` so the input + agent
          picker are visible at all times, no matter how long the thread.
          Suggestions live in the scroll area above (not here) so this footer
          stays compact and never gets pushed off-screen. */}
      <div style={{
        display: "flex", flexDirection: "column",
        flexShrink: 0,
        background: C.bg1,
        borderTop: `1px solid ${C.b0}`,
      }}>

      {/* Voice errors are now surfaced via the VOICE pill in the status strip
          above — no inline banners needed. The chat backend (/chat) being
          offline still shows below since that's a separate concern. */}

      {connStatus === "offline" && (
        <div style={{
          margin: "0 14px 8px", padding: "8px 12px",
          background: `${C.red}10`, border: `1px solid ${C.red}3A`,
          borderRadius: 6, fontFamily: C.fontMono, fontSize: 10, color: C.red,
        }}>
          BACKEND OFFLINE — run: <strong style={{ color: C.heading }}>uvicorn server:app --reload --port 8000</strong>
        </div>
      )}

      {uploadState && (
        <div style={{
          margin: "0 14px 6px", padding: "6px 11px",
          display: "flex", alignItems: "center", gap: 7,
          background: uploadState === "error" ? `${C.red}10`
                   : uploadState === "done"  ? `${C.green}10`
                                              : `${C.primary}10`,
          border: `1px solid ${
            uploadState === "error" ? `${C.red}3A`
          : uploadState === "done"  ? `${C.green}3A`
                                    : `${C.primary}3A`
          }`,
          borderRadius: 6, fontFamily: C.fontMono, fontSize: 10, color: C.t1,
          letterSpacing: ".06em",
        }}>
          {uploadState === "uploading" && (
            <><span className="typ-dot"/><span className="typ-dot"/><span className="typ-dot"/>
              <span style={{ marginLeft: 6 }}>ANALYSING {uploadName}…</span></>
          )}
          {uploadState === "done" && (
            <><span style={{ color: C.green }}>✓</span>
              <span style={{ marginLeft: 6, color: C.green }}>ANALYSIS COMPLETE — {uploadName}</span></>
          )}
          {uploadState === "error" && (
            <><span style={{ color: C.red }}>✗</span>
              <span style={{ marginLeft: 6, color: C.red }}>UPLOAD FAILED — try again</span></>
          )}
        </div>
      )}

      {/* FAQ PANEL — collapsible. Always present (toggleable, never auto-hidden)
          and lives just above the AgentPicker. Users can run a saved prompt
          with one click, add their own (persisted via /faqs), or delete the
          ones they added. Built-ins are read-only. */}
      <div style={{
        borderTop: `1px solid ${C.b0}`,
        background: C.bg1,
      }}>
        <button
          type="button"
          onClick={() => setFaqOpen(o => !o)}
          title={faqOpen ? "Collapse saved questions" : "Expand saved questions"}
          style={{
            width: "100%", display: "flex", alignItems: "center", gap: 8,
            padding: "8px 13px", background: "transparent",
            border: "none", cursor: "pointer", color: C.t2,
          }}>
          <span style={{
            display: "inline-block",
            transform: faqOpen ? "rotate(90deg)" : "rotate(0deg)",
            transition: "transform .15s", fontSize: 10, color: C.t3,
          }}>▶</span>
          <span style={labelStyle(9, C.t2)}>TRY ASKING</span>
          <span style={{ ...labelStyle(9, C.t3), marginLeft: "auto" }}>
            {faqs.length}
          </span>
        </button>

        {faqOpen && (
          <div style={{
            padding: "2px 13px 10px", display: "flex",
            flexDirection: "column", gap: 6,
          }}>
            {faqs.map(f => (
              <div key={f.id} style={{
                display: "flex", alignItems: "stretch", gap: 0,
                borderRadius: 8, overflow: "hidden",
                border: `1px solid ${C.b0}`,
              }}>
                <button
                  onClick={() => send(f.text)}
                  disabled={busy}
                  style={{
                    flex: 1, textAlign: "left", padding: "8px 11px",
                    background: C.bg2, border: "none", color: C.t1,
                    fontSize: 12, fontFamily: C.fontUi,
                    cursor: busy ? "default" : "pointer",
                    transition: "all .15s",
                  }}
                  onMouseEnter={e => {
                    if (busy) return;
                    e.currentTarget.style.color = C.heading;
                  }}
                  onMouseLeave={e => {
                    e.currentTarget.style.color = C.t1;
                  }}>
                  {f.text}
                </button>
                {!f.builtin && (
                  <button
                    onClick={() => deleteFaq(f.id)}
                    disabled={faqBusy}
                    title="Delete this saved question"
                    style={{
                      width: 32, background: C.bg2,
                      border: "none", borderLeft: `1px solid ${C.b0}`,
                      color: C.t3, cursor: faqBusy ? "default" : "pointer",
                      fontFamily: C.fontMono, fontSize: 14, lineHeight: 1,
                      transition: "color .15s",
                    }}
                    onMouseEnter={e => { if (!faqBusy) e.currentTarget.style.color = C.red; }}
                    onMouseLeave={e => { e.currentTarget.style.color = C.t3; }}>
                    ×
                  </button>
                )}
              </div>
            ))}

            {/* Add-new row */}
            <div style={{ display: "flex", gap: 6, marginTop: 4 }}>
              <input
                value={newFaqText}
                onChange={e => { setNewFaqText(e.target.value); setFaqError(""); }}
                onKeyDown={e => { if (e.key === "Enter") { e.preventDefault(); addFaq(); } }}
                placeholder="Save a frequent question…"
                maxLength={200}
                style={{
                  flex: 1, background: C.bg2, border: `1px solid ${C.b0}`,
                  borderRadius: 6, padding: "7px 10px",
                  fontSize: 12, fontFamily: C.fontUi, color: C.t0,
                  outline: "none",
                }}
                onFocus={e => e.currentTarget.style.borderColor = C.b2}
                onBlur={e => e.currentTarget.style.borderColor = C.b0}/>
              <button
                onClick={addFaq}
                disabled={!newFaqText.trim() || faqBusy}
                style={{
                  padding: "0 12px", borderRadius: 6,
                  background: (!newFaqText.trim() || faqBusy) ? C.bg3 : C.primary,
                  border: `1px solid ${(!newFaqText.trim() || faqBusy) ? C.b0 : C.primary}`,
                  color: (!newFaqText.trim() || faqBusy) ? C.t3 : "#0a0f18",
                  fontFamily: C.fontMono, fontSize: 10, fontWeight: 700,
                  letterSpacing: ".08em",
                  cursor: (!newFaqText.trim() || faqBusy) ? "default" : "pointer",
                }}>
                SAVE
              </button>
            </div>

            {faqError && (
              <div style={{
                fontFamily: C.fontMono, fontSize: 10, color: C.red,
                marginTop: 2,
              }}>
                {faqError}
              </div>
            )}
          </div>
        )}
      </div>

      {/* AGENT + WORKFLOW PICKER */}
      <AgentPicker
        selected={selectedAgents}
        onChange={onAgentsChange}
        activeWorkflowId={activeWorkflowId}
        onWorkflowPrompt={(p) => setInput(p)}
        onWorkflowChange={setActiveWorkflowId}
      />

      {/* INPUT ROW */}
      <div style={{
        padding: "10px 14px 12px", borderTop: `1px solid ${C.b0}`,
        background: C.bg1, display: "flex", gap: 7,
        alignItems: "flex-end",
      }}>
        <input ref={fileInputRef} type="file"
          accept=".pdf,.docx,.txt,.csv,.xlsx,.md,.png,.jpg,.jpeg,.webp"
          style={{ display: "none" }} onChange={handleUpload}/>

        {iconBtn({
          onClick: () => fileInputRef.current?.click(),
          disabled: busy, title: "Add document to knowledge base (PDF / DOCX / CSV / XLSX / image)",
          children: ICON.upload(14),
        })}

        <textarea
          ref={inputRef}
          value={input}
          onChange={e => setInput(e.target.value)}
          onKeyDown={onKey}
          rows={1}
          placeholder="Ask about your financials… (Shift+Enter for newline)"
          style={{
            flex: 1, background: C.bg2, border: `1px solid ${C.b0}`,
            borderRadius: 8, padding: "9px 12px", fontSize: 13,
            fontFamily: C.fontUi, color: C.t0,
            resize: "none", outline: "none", lineHeight: 1.5,
            // The auto-resize effect drives `height` directly. `maxHeight`
            // caps growth at ~5 lines so a long paste doesn't push the
            // footer off-screen.
            maxHeight: 120, overflowY: "auto",
            transition: "border-color .15s",
          }}
          onFocus={e => e.target.style.borderColor = C.b2}
          onBlur={e => e.target.style.borderColor = C.b0}
        />

        {iconBtn({
          onClick: reset, title: "Reset conversation",
          children: ICON.reset(13),
        })}

        {iconBtn({
          active: voiceActive,
          accent: voiceColor,
          onClick: () => (voiceActive ? stopVoiceSession() : startVoiceSession()),
          title: voiceActive ? "Stop voice session" : "Start voice session",
          children: voiceActive ? ICON.mic(14) : ICON.micOff(14),
        })}

        <button onClick={() => send()} disabled={!input.trim() || busy}
          title="Send"
          style={{
            width: 36, height: 36,
            background: (!input.trim() || busy) ? C.bg3 : C.primary,
            border: `1px solid ${(!input.trim() || busy) ? C.b0 : C.primary}`,
            borderRadius: 8,
            cursor: (!input.trim() || busy) ? "default" : "pointer",
            display: "flex", alignItems: "center", justifyContent: "center",
            flexShrink: 0, transition: "all .15s",
          }}
          onMouseEnter={e => {
            if (input.trim() && !busy) {
              e.currentTarget.style.boxShadow = `0 0 14px ${C.primary}73`;
            }
          }}
          onMouseLeave={e => e.currentTarget.style.boxShadow = ""}>
          {ICON.send(13)}
        </button>
      </div>

      </div>
      {/* ── /footer ── */}
    </div>
  );
}
