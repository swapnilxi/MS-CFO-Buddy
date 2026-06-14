// @ts-nocheck
import { useCallback, useEffect, useRef, useState } from "react";
import AgentPicker from "../../../components/agents/AgentPicker";
import AgentReplyCard from "../../../components/agents/AgentReplyCard";
import { C } from "./theme";

const API = import.meta.env.VITE_API_URL || "http://127.0.0.1:8000";

/**
 * Compare Response — side-by-side public-KB vs public+private answers.
 *
 * Files attached here go into a tab-local /compare/session/<sid> store on
 * the backend and are NEVER written to Microsoft_CFOBuddy. Detaching a file or
 * unmounting the view drops it from the server side too.
 */
export default function CompareResponseView() {
  const sessionIdRef = useRef(
    (typeof globalThis !== "undefined" && globalThis.crypto?.randomUUID?.())
      || `compare-${Date.now()}-${Math.random().toString(16).slice(2)}`
  );
  const sid = sessionIdRef.current;
  const privateInputRef = useRef(null);
  const publicInputRef  = useRef(null);

  const [files,          setFiles]          = useState([]);   // session-only files
  const [publicStatus,   setPublicStatus]   = useState({      // live /rag/status
    rows: null, table: "Loading...", uploading: false,
  });
  const [selectedAgents, setSelectedAgents] = useState([]);   // string[]; [] → default
  const [turns,          setTurns]          = useState([]);
  const [input,          setInput]          = useState("");
  const [busy,           setBusy]           = useState(false);
  const [error,          setError]          = useState("");

  /* Best-effort server cleanup when the view unmounts. We use sendBeacon
     so it survives full-page closes; on tab switches React unmounts the
     component, which is also when we want to free server memory. */
  useEffect(() => {
    return () => {
      try {
        const url = `${API}/compare/session/${sid}`;
        if (navigator?.sendBeacon) {
          // sendBeacon only does POST — fall back to fetch on unmount.
          fetch(url, { method: "DELETE", keepalive: true }).catch(() => {});
        } else {
          fetch(url, { method: "DELETE" }).catch(() => {});
        }
      } catch { /* noop */ }
    };
  }, [sid]);

  const refreshFiles = useCallback(async () => {
    try {
      const r = await fetch(`${API}/compare/session/${sid}`);
      if (r.ok) {
        const d = await r.json();
        setFiles(d.files || []);
      }
    } catch { /* noop */ }
  }, [sid]);

  const refreshPublicStatus = useCallback(async () => {
    try {
      const r = await fetch(`${API}/rag/status`);
      if (r.ok) {
        const d = await r.json();
        setPublicStatus(s => ({
          ...s,
          rows:  d?.ok ? d.rows_total : null,
          table: d?.table || s.table,
        }));
      }
    } catch { /* noop */ }
  }, []);

  /* Pull the public-KB row count once on mount so the left column has a
     live number from the start. Re-runs after every public upload. */
  useEffect(() => { refreshPublicStatus(); }, [refreshPublicStatus]);

  /* ─── Public upload (writes to Microsoft_CFOBuddy) ─────────────────────── */

  const onPickPublicFile = useCallback(async (e) => {
    const file = e.target.files?.[0];
    if (!file) return;
    e.target.value = "";
    setError("");
    setPublicStatus(s => ({ ...s, uploading: true }));
    try {
      const form = new FormData();
      form.append("file", file);
      const r = await fetch(`${API}/upload`, { method: "POST", body: form });
      if (!r.ok) {
        const err = await r.json().catch(() => ({ detail: r.statusText }));
        setError(`Public upload failed: ${err.detail || r.status}`);
        return;
      }
      /* /upload also runs an LLM summary which we don't surface here — we
         only care that the chunks landed in pgvector. Show how many. */
      const d = await r.json();
      await refreshPublicStatus();
      if (d?.indexed_chunks != null) {
        // brief inline confirmation
        setError("");
      }
    } catch (ex) {
      setError(`Public upload failed: ${ex?.message || ex}`);
    } finally {
      setPublicStatus(s => ({ ...s, uploading: false }));
    }
  }, [refreshPublicStatus]);

  /* ─── Private (session-only) attach ──────────────────────────────── */

  const onPickPrivateFile = useCallback(async (e) => {
    const file = e.target.files?.[0];
    if (!file) return;
    e.target.value = "";        // allow re-uploading same name
    setError("");
    setBusy(true);
    try {
      const form = new FormData();
      form.append("file", file);
      form.append("session_id", sid);
      const r = await fetch(`${API}/compare/attach`, { method: "POST", body: form });
      if (!r.ok) {
        const err = await r.json().catch(() => ({ detail: r.statusText }));
        setError(`Attach failed: ${err.detail || r.status}`);
        return;
      }
      const d = await r.json();
      setFiles(d.files || []);
    } catch (ex) {
      setError(`Attach failed: ${ex?.message || ex}`);
    } finally {
      setBusy(false);
    }
  }, [sid]);

  const removeFile = useCallback(async (filename) => {
    try {
      const r = await fetch(
        `${API}/compare/attach/${sid}/${encodeURIComponent(filename)}`,
        { method: "DELETE" }
      );
      if (r.ok) {
        const d = await r.json();
        setFiles(d.files || []);
      }
    } catch { /* noop */ }
  }, [sid]);

  const clearSession = useCallback(async () => {
    try {
      await fetch(`${API}/compare/session/${sid}`, { method: "DELETE" });
    } catch { /* noop */ }
    setFiles([]);
    setTurns([]);
    setError("");
  }, [sid]);

  /* Refresh: drop cached embeddings + chat history but keep the attached
     files, so the next query re-embeds them. Useful for re-running the
     comparison on the same file (or a new question) with a clean slate. */
  const refreshSession = useCallback(async () => {
    setBusy(true);
    try {
      const r = await fetch(
        `${API}/compare/session/${sid}/refresh`,
        { method: "POST" }
      );
      if (r.ok) {
        const d = await r.json();
        if (Array.isArray(d.files)) setFiles(d.files);
      }
    } catch { /* noop */ } finally {
      setBusy(false);
    }
    setTurns([]);
    setError("");
  }, [sid]);

  /* ─── Send a question ────────────────────────────────────────────── */

  const send = useCallback(async () => {
    const msg = input.trim();
    if (!msg || busy) return;
    setBusy(true);
    setError("");
    setInput("");

    /* Optimistic turn: show the user's message immediately with empty
       reply slots so they see progress before the network round-trip. */
    const optimistic = { message: msg, publicReplies: [], privateReplies: [], pending: true };
    setTurns(t => [...t, optimistic]);

    /* Default to the AI Finance agent when nothing is picked — matches
       /chat's behaviour and keeps the comparison meaningful. */
    const agents = selectedAgents.length > 0 ? selectedAgents : ["ai_finance_agent"];

    try {
      const r = await fetch(`${API}/compare/chat`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          message:    msg,
          session_id: sid,
          agents,
        }),
      });
      if (!r.ok) {
        const err = await r.json().catch(() => ({ detail: r.statusText }));
        setError(`Chat error: ${err.detail || r.status}`);
        setTurns(t => t.slice(0, -1));         // drop the optimistic turn
        return;
      }
      const d = await r.json();
      setTurns(t => {
        const next = [...t];
        next[next.length - 1] = {
          message:         msg,
          publicReplies:   d.responses_public  || [],
          privateReplies:  d.responses_private || [],
          publicTraceId:   d.trace_id_public   || d.trace_id || null,
          privateTraceId:  d.trace_id_private  || d.trace_id || null,
          pending:         false,
        };
        return next;
      });
      if (Array.isArray(d.files)) setFiles(d.files);
    } catch (ex) {
      setError(`Chat error: ${ex?.message || ex}`);
      setTurns(t => t.slice(0, -1));
    } finally {
      setBusy(false);
    }
  }, [input, busy, sid, selectedAgents]);

  const onKey = (e) => {
    if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); send(); }
  };

  const hasPrivateDocs = files.length > 0;

  /* ─── Render ─────────────────────────────────────────────────────── */

  return (
    <div style={{
      height: "100%", overflow: "hidden",
      display: "grid", gridTemplateRows: "auto auto auto 1fr",
      background: C.bg0, color: C.t0,
      fontFamily: C.fontUi,
    }}>
      {/* Header */}
      <div style={{
        padding: "16px 22px 12px",
        borderBottom: `1px solid ${C.b0}`,
        display: "flex", alignItems: "baseline", gap: 14,
      }}>
        <div style={{
          fontFamily: C.fontDisplay, fontSize: 22,
          color: C.heading, letterSpacing: ".01em",
        }}>
          Compare Response
        </div>
        <div style={{
          fontFamily: C.fontMono, fontSize: 10, letterSpacing: ".12em",
          color: C.t3, textTransform: "uppercase",
        }}>
          PUBLIC KB · vs · PUBLIC + PRIVATE
        </div>
        <div style={{ marginLeft: "auto", display: "flex", gap: 8 }}>
          <button onClick={refreshSession}
            disabled={busy || (files.length === 0 && turns.length === 0)}
            title="Drop cached embeddings + chat history, keep attached files (re-runs from scratch)"
            style={pillBtn}>
            REFRESH SESSION
          </button>
          <button onClick={clearSession}
            disabled={busy && files.length === 0 && turns.length === 0}
            title="Drop all session files + reset the conversation"
            style={pillBtn}>
            CLEAR SESSION
          </button>
        </div>
      </div>

      {/* Hidden file inputs — clicked programmatically from each column. */}
      <input ref={publicInputRef} type="file" hidden
        accept=".pdf,.docx,.csv,.xlsx,.txt,.md,application/pdf"
        onChange={onPickPublicFile}/>
      <input ref={privateInputRef} type="file" hidden
        accept=".pdf,.docx,.csv,.xlsx,.txt,.md,application/pdf"
        onChange={onPickPrivateFile}/>

      {/* Agent picker + composer */}
      <div style={{ borderBottom: `1px solid ${C.b0}` }}>
        <AgentPicker
          selected={selectedAgents}
          onChange={setSelectedAgents}
          onWorkflowPrompt={(p) => setInput(p)}
        />
        <div style={{
          display: "flex", alignItems: "center", gap: 9,
          padding: "10px 22px",
        }}>
          <input value={input}
            placeholder="Ask anything — the answer will be shown twice, with and without your attached docs"
            onChange={e => setInput(e.target.value)}
            onKeyDown={onKey}
            disabled={busy}
            style={{
              flex: 1, padding: "10px 13px", borderRadius: 8,
              background: C.bg2, border: `1px solid ${C.b0}`,
              color: C.t0, outline: "none",
              fontFamily: C.fontUi, fontSize: 13.5,
            }}/>
          <button onClick={send}
            disabled={busy || !input.trim()}
            style={{
              padding: "10px 16px", borderRadius: 8,
              background: input.trim() && !busy ? C.primary : C.bg3,
              border: `1px solid ${input.trim() && !busy ? C.primary : C.b0}`,
              color: input.trim() && !busy ? "#071510" : C.t3,
              fontFamily: C.fontMono, fontSize: 10, letterSpacing: ".12em",
              fontWeight: 700, cursor: busy ? "wait" : "pointer",
            }}>
            {busy ? "RUNNING…" : "COMPARE"}
          </button>
        </div>
        {error && (
          <div style={{
            padding: "0 22px 10px",
            color: C.red, fontFamily: C.fontMono, fontSize: 11,
          }}>{error}</div>
        )}
      </div>

      {/* Two-column response area */}
      <div style={{
        overflow: "auto",
        padding: "14px 22px 22px",
        display: "grid",
        gridTemplateColumns: "1fr 1fr",
        gap: 16,
      }}>
        <Column
          label="PUBLIC KB"
          subLabel={
            publicStatus.rows == null
              ? `${publicStatus.table} · loading…`
              : `${publicStatus.table} · ${publicStatus.rows} rows · permanent`
          }
          accent={C.t1}
          turns={turns} side="publicReplies"
          attach={{
            label:    publicStatus.uploading ? "UPLOADING…" : "+ ADD TO PUBLIC KB",
            onClick:  () => publicInputRef.current?.click(),
            disabled: publicStatus.uploading,
            tone:     "neutral",
            hint:     `Embeds + persists to ${publicStatus.table}. Visible to every chat.`,
          }}
        />
        <Column
          label={hasPrivateDocs ? "PUBLIC KB + PRIVATE DOCS" : "PUBLIC KB + PRIVATE DOCS"}
          subLabel={hasPrivateDocs
            ? `${files.length} private file${files.length > 1 ? "s" : ""} · session-only`
            : "No private docs yet · session-only (never embedded)"}
          accent={hasPrivateDocs ? C.primary : C.t1}
          turns={turns} side="privateReplies"
          attach={{
            label:    "+ ATTACH PRIVATE FILE",
            onClick:  () => privateInputRef.current?.click(),
            disabled: busy,
            tone:     hasPrivateDocs ? "active" : "neutral",
            hint:     "Stays in memory · gone when you detach or close the tab.",
          }}
          chips={files.map(f => ({
            key:   f.filename,
            label: f.filename,
            title: `${f.chars} chars`,
            onRemove: () => removeFile(f.filename),
          }))}
        />
      </div>
    </div>
  );
}


/* ─── Column ──────────────────────────────────────────────────────────── */

function Column({ label, subLabel, accent, turns, side, attach, chips }) {
  return (
    <div style={{
      display: "flex", flexDirection: "column", gap: 10,
      minHeight: 0,
    }}>
      <div style={{
        position: "sticky", top: 0, zIndex: 1,
        background: C.bg0,
        padding: "2px 0 10px",
        borderBottom: `1px solid ${C.b0}`,
        display: "flex", flexDirection: "column", gap: 8,
      }}>
        <div style={{
          display: "flex", alignItems: "baseline",
          justifyContent: "space-between", gap: 10,
        }}>
          <div style={{ minWidth: 0 }}>
            <div style={{
              fontFamily: C.fontMono, fontSize: 10, letterSpacing: ".14em",
              color: accent, fontWeight: 700,
            }}>{label}</div>
            <div style={{
              fontFamily: C.fontMono, fontSize: 9.5, color: C.t3, marginTop: 2,
              whiteSpace: "nowrap", overflow: "hidden", textOverflow: "ellipsis",
            }}>{subLabel}</div>
          </div>
          {attach && (
            <button onClick={attach.onClick} disabled={attach.disabled}
              title={attach.hint}
              style={{
                flexShrink: 0,
                display: "inline-flex", alignItems: "center", gap: 6,
                padding: "6px 10px", borderRadius: 6,
                background: attach.tone === "active" ? `${C.primary}14` : C.bg2,
                border: `1px solid ${attach.tone === "active" ? `${C.primary}55` : C.b0}`,
                color:  attach.tone === "active" ? C.primary : C.t1,
                fontFamily: C.fontMono, fontSize: 9.5, letterSpacing: ".08em",
                fontWeight: 600,
                cursor: attach.disabled ? "wait" : "pointer",
                opacity: attach.disabled ? 0.6 : 1,
              }}>
              {attach.label}
            </button>
          )}
        </div>
        {chips && chips.length > 0 && (
          <div style={{ display: "flex", flexWrap: "wrap", gap: 5 }}>
            {chips.map(c => (
              <span key={c.key} style={{
                display: "inline-flex", alignItems: "center", gap: 6,
                padding: "3px 5px 3px 9px", borderRadius: 12,
                background: C.bg2, border: `1px solid ${C.b0}`,
                fontFamily: C.fontMono, fontSize: 9.5, color: C.t1,
                maxWidth: "100%",
              }}>
                <span title={c.title} style={{
                  overflow: "hidden", textOverflow: "ellipsis",
                  whiteSpace: "nowrap", maxWidth: 180,
                }}>{c.label}</span>
                {c.onRemove && (
                  <button onClick={c.onRemove} title="Remove from session"
                    style={{
                      border: "none", background: "transparent", color: C.t3,
                      cursor: "pointer", padding: "0 3px", fontSize: 12,
                      lineHeight: 1,
                    }}>×</button>
                )}
              </span>
            ))}
          </div>
        )}
      </div>

      {turns.length === 0 && (
        <div style={{
          padding: "22px 6px", border: `1px dashed ${C.b0}`, borderRadius: 8,
          color: C.t3, fontFamily: C.fontMono, fontSize: 11,
          textAlign: "center",
        }}>
          Ask a question to compare answers side by side.
        </div>
      )}

      {turns.map((t, i) => {
        const replies = t[side] || [];
        const traceId = side === "publicReplies"
          ? t.publicTraceId
          : t.privateTraceId;
        return (
          <div key={i} style={{ display: "flex", flexDirection: "column", gap: 8 }}>
            <div style={{
              alignSelf: "flex-end", maxWidth: "92%",
              padding: "7px 11px", borderRadius: "10px 2px 10px 10px",
              background: `${C.primary}1c`, border: `1px solid ${C.primary}33`,
              fontSize: 12.5, lineHeight: 1.55, color: C.t0,
            }}>
              {t.message}
            </div>
            {t.pending && replies.length === 0 && (
              <div style={{
                color: C.t3, fontFamily: C.fontMono, fontSize: 10,
                padding: "6px 4px",
              }}>thinking…</div>
            )}
            {replies.map((r, j) => (
              <AgentReplyCard key={j} reply={r} traceId={traceId}/>
            ))}
          </div>
        );
      })}
    </div>
  );
}

const pillBtn = {
  padding: "6px 12px", borderRadius: 6,
  background: C.bg2, border: `1px solid ${C.b0}`,
  color: C.t1, fontFamily: C.fontMono, fontSize: 9.5,
  letterSpacing: ".12em", fontWeight: 600,
  cursor: "pointer",
};
