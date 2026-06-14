"use client";
// src/components/AgentAdvice.jsx
import { useState, useEffect, useRef } from "react";

const BACKEND_URL = import.meta.env.VITE_API_URL ? `${import.meta.env.VITE_API_URL}/chat` : "http://localhost:8000/chat";

function buildContextMessage(inputs, metrics) {
  return `[DASHBOARD CONTEXT]
CAC: ₹${inputs.cac} | ARPU: ₹${inputs.arpu}/mo | Churn: ${inputs.churn}% | Margin: ${inputs.margin}%
LTV: ₹${metrics.ltv?.toFixed(0)} | LTV:CAC: ${metrics.ltvCacRatio?.toFixed(2)}x | Payback: ${metrics.payback?.toFixed(1)} mo | Break-even: M${metrics.breakEvenMonth ?? "N/A"}`;
}

const SUGGESTED = [
  "Which lever should I pull first?",
  "What if churn drops to 1.5%?",
  "Is my LTV:CAC healthy?",
  "How do I reduce payback period?",
];

// Renders inline **bold** text
function InlineText({ text }) {
  const parts = text.split(/\*\*(.*?)\*\*/g);
  return (
    <>
      {parts.map((p, i) =>
        i % 2 === 1
          ? <strong key={i} style={{ color: "#7dd3fc", fontWeight: 600 }}>{p}</strong>
          : <span key={i}>{p}</span>
      )}
    </>
  );
}

// Properly formatted message renderer — left-aligned, hierarchical
function FormattedMessage({ text }) {
  const rawLines = text.split("\n");

  const blocks = [];
  let i = 0;

  while (i < rawLines.length) {
    const line = rawLines[i].trim();

    if (!line) { i++; continue; }

    // Section header — ALL CAPS line, or ends with colon and is short
    const isHeader =
      /^[A-Z][A-Z\s\-:]{3,}$/.test(line) ||
      (line.endsWith(":") && line.length < 50 && !/^[-•*]/.test(line));

    if (isHeader) {
      blocks.push({ type: "header", text: line.replace(/:$/, "") });
      i++;
      continue;
    }

    // Numbered list item: "1. ...", "2. ..."
    const numberedMatch = line.match(/^(\d+)\.\s+(.+)/);
    if (numberedMatch) {
      const items = [];
      while (i < rawLines.length) {
        const l = rawLines[i].trim();
        const m = l.match(/^(\d+)\.\s+(.+)/);
        if (m) { items.push(m[2]); i++; }
        else break;
      }
      blocks.push({ type: "numbered", items });
      continue;
    }

    // Bullet list item: "- ...", "• ...", "* ..."
    const bulletMatch = line.match(/^[-•*]\s+(.+)/);
    if (bulletMatch) {
      const items = [];
      while (i < rawLines.length) {
        const l = rawLines[i].trim();
        const m = l.match(/^[-•*]\s+(.+)/);
        if (m) { items.push(m[1]); i++; }
        else break;
      }
      blocks.push({ type: "bullet", items });
      continue;
    }

    // Metric / key-value line: "Label: value" or "Label — value"
    const kvMatch = line.match(/^([^:–—]+)[:\s–—]+(.+)$/);
    if (kvMatch && kvMatch[1].length < 30 && !kvMatch[1].match(/\s{2,}/)) {
      blocks.push({ type: "kv", label: kvMatch[1].trim(), value: kvMatch[2].trim() });
      i++;
      continue;
    }

    // Plain paragraph
    blocks.push({ type: "para", text: line });
    i++;
  }

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 8 }}>
      {blocks.map((block, idx) => {
        if (block.type === "header") {
          return (
            <div key={idx} style={{
              fontSize: 9, fontFamily: "monospace", letterSpacing: ".12em",
              color: "#3a6490", textTransform: "uppercase",
              paddingBottom: 2, borderBottom: "1px solid #0d2240",
              marginTop: idx > 0 ? 4 : 0,
            }}>
              {block.text}
            </div>
          );
        }

        if (block.type === "bullet") {
          return (
            <div key={idx} style={{ display: "flex", flexDirection: "column", gap: 5 }}>
              {block.items.map((item, j) => (
                <div key={j} style={{ display: "flex", gap: 8, alignItems: "flex-start" }}>
                  <span style={{
                    color: "#1a6ee8", flexShrink: 0, fontSize: 8, marginTop: 5,
                  }}>◆</span>
                  <span style={{ lineHeight: 1.6 }}><InlineText text={item} /></span>
                </div>
              ))}
            </div>
          );
        }

        if (block.type === "numbered") {
          return (
            <div key={idx} style={{ display: "flex", flexDirection: "column", gap: 5 }}>
              {block.items.map((item, j) => (
                <div key={j} style={{ display: "flex", gap: 8, alignItems: "flex-start" }}>
                  <span style={{
                    color: "#1a6ee8", flexShrink: 0, fontSize: 10,
                    fontFamily: "monospace", minWidth: 14, marginTop: 1,
                  }}>{j + 1}.</span>
                  <span style={{ lineHeight: 1.6 }}><InlineText text={item} /></span>
                </div>
              ))}
            </div>
          );
        }

        if (block.type === "kv") {
          return (
            <div key={idx} style={{
              display: "flex", justifyContent: "space-between",
              alignItems: "center", gap: 12,
              padding: "4px 0", borderBottom: "1px solid #0a1a2e",
              fontFamily: "monospace", fontSize: 12,
            }}>
              <span style={{ color: "#3a6490", flexShrink: 0 }}>{block.label}</span>
              <span style={{ color: "#cce4ff", textAlign: "right" }}>
                <InlineText text={block.value} />
              </span>
            </div>
          );
        }

        // para
        return (
          <div key={idx} style={{ lineHeight: 1.7 }}>
            <InlineText text={block.text} />
          </div>
        );
      })}
    </div>
  );
}

export default function AgentAdvice({ inputs, metrics }) {
  const [messages, setMessages] = useState([]);
  const [input, setInput]       = useState("");
  const [loading, setLoading]   = useState(false);
  const hasFired                = useRef(false);
  const bottomRef               = useRef(null);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, loading]);

  // Fire initial question exactly once
  useEffect(() => {
    if (hasFired.current) return;
    hasFired.current = true;
    sendToAgent("Which ONE lever should I pull first for the biggest impact?", true);
  }, []); // eslint-disable-line react-hooks/exhaustive-deps

  async function sendToAgent(userText, isAuto = false) {
    if (!userText.trim() || loading) return;

    const fullMessage = `${buildContextMessage(inputs, metrics)}\n\nUser: ${userText}`;

    if (!isAuto) {
      setMessages(prev => [...prev, { role: "user", text: userText }]);
    }
    setLoading(true);

    try {
      const res = await fetch(BACKEND_URL, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ message: fullMessage }),
      });

      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const data = await res.json();
      const reply = data?.response ?? "No response received.";
      setMessages(prev => [...prev, { role: "agent", text: reply }]);
    } catch {
      setMessages(prev => [
        ...prev,
        {
          role: "agent",
          text: `**Backend offline.**\n\nStart your server:\n- uvicorn server:app --reload --port 8000`,
        },
      ]);
    } finally {
      setLoading(false);
    }
  }

  function handleSend() {
    const text = input.trim();
    if (!text || loading) return;
    setInput("");
    sendToAgent(text);
  }

  function handleKeyDown(e) {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      handleSend();
    }
  }

  const userHasSpoken = messages.some(m => m.role === "user");

  return (
    <div style={{
      display: "flex", flexDirection: "column",
      background: "#081628", border: "1px solid #0d2240",
      borderRadius: 10, overflow: "hidden",
    }}>

      {/* ── Messages ── */}
      <div style={{
        overflowY: "auto", padding: "16px 14px",
        display: "flex", flexDirection: "column", gap: 14,
        maxHeight: 460, minHeight: 120,
      }}>

        {messages.map((m, i) => (
          <div key={i} style={{
            display: "flex",
            flexDirection: m.role === "user" ? "row-reverse" : "row",
            alignItems: "flex-start", gap: 10,
          }}>
            {m.role === "agent" && (
              <div style={{
                width: 28, height: 28, borderRadius: "50%", flexShrink: 0,
                background: "linear-gradient(135deg, #1a6ee8, #0b1e36)",
                border: "1px solid #1a6ee8",
                display: "flex", alignItems: "center", justifyContent: "center",
                fontSize: 11, marginTop: 2,
              }}>⬡</div>
            )}

            <div style={{
              maxWidth: "86%",
              background: m.role === "user" ? "#0d2c50" : "#081f3a",
              border: `1px solid ${m.role === "user" ? "#1a4a7a" : "#0f2d50"}`,
              borderRadius: m.role === "user"
                ? "14px 14px 4px 14px"
                : "14px 14px 14px 4px",
              padding: "11px 14px",
              fontSize: 13, lineHeight: 1.7,
              color: m.role === "user" ? "#93c5fd" : "#cce4ff",
              fontFamily: "'Outfit', sans-serif",
              textAlign: "left",
            }}>
              {m.role === "agent"
                ? <FormattedMessage text={m.text} />
                : m.text
              }
            </div>
          </div>
        ))}

        {/* Typing dots */}
        {loading && (
          <div style={{ display: "flex", alignItems: "center", gap: 10 }}>
            <div style={{
              width: 28, height: 28, borderRadius: "50%", flexShrink: 0,
              background: "linear-gradient(135deg, #1a6ee8, #0b1e36)",
              border: "1px solid #1a6ee8",
              display: "flex", alignItems: "center", justifyContent: "center",
              fontSize: 11,
            }}>⬡</div>
            <div style={{
              background: "#081f3a", border: "1px solid #0f2d50",
              borderRadius: "14px 14px 14px 4px",
              padding: "12px 16px", display: "flex", gap: 5, alignItems: "center",
            }}>
              {[0, 1, 2].map(n => (
                <div key={n} style={{
                  width: 7, height: 7, borderRadius: "50%", background: "#1a6ee8",
                  animation: "blink 1.4s ease-in-out infinite",
                  animationDelay: `${n * 0.22}s`,
                }} />
              ))}
            </div>
          </div>
        )}

        <div ref={bottomRef} />
      </div>

      {/* ── Suggested chips — until user sends first message ── */}
      {!userHasSpoken && !loading && messages.length > 0 && (
        <div style={{
          padding: "0 14px 12px",
          display: "flex", flexWrap: "wrap", gap: 7,
        }}>
          {SUGGESTED.map(q => (
            <button
              key={q}
              onClick={() => sendToAgent(q)}
              style={{
                background: "transparent",
                border: "1px solid #0d2240",
                borderRadius: 20, padding: "5px 12px",
                color: "#4d8ab8", fontSize: 11,
                fontFamily: "monospace", cursor: "pointer",
                transition: "all 0.15s",
              }}
              onMouseEnter={e => {
                e.currentTarget.style.borderColor = "#1a6ee8";
                e.currentTarget.style.color = "#93c5fd";
              }}
              onMouseLeave={e => {
                e.currentTarget.style.borderColor = "#0d2240";
                e.currentTarget.style.color = "#4d8ab8";
              }}
            >{q}</button>
          ))}
        </div>
      )}

      {/* ── Input ── */}
      <div style={{
        display: "flex", gap: 8, padding: "11px 12px",
        borderTop: "1px solid #0d2240", background: "#050f1e",
      }}>
        <input
          value={input}
          onChange={e => setInput(e.target.value)}
          onKeyDown={handleKeyDown}
          placeholder="Ask CFO Buddy anything…"
          disabled={loading}
          style={{
            flex: 1, background: "#081628",
            border: "1px solid #0d2240", borderRadius: 8,
            padding: "9px 13px", color: "#cce4ff",
            fontSize: 12.5, fontFamily: "monospace",
            outline: "none", opacity: loading ? 0.5 : 1,
            transition: "border-color 0.15s",
          }}
          onFocus={e => e.target.style.borderColor = "#1a6ee8"}
          onBlur={e => e.target.style.borderColor = "#0d2240"}
        />
        <button
          onClick={handleSend}
          disabled={loading || !input.trim()}
          style={{
            background: loading || !input.trim() ? "#0b1e36" : "#1a6ee8",
            border: "none", borderRadius: 8,
            padding: "9px 15px", flexShrink: 0,
            color: loading || !input.trim() ? "#1e3a5a" : "#fff",
            fontSize: 16, cursor: loading || !input.trim() ? "default" : "pointer",
            transition: "background 0.15s",
          }}
          onMouseEnter={e => {
            if (!loading && input.trim()) e.currentTarget.style.background = "#2d88ff";
          }}
          onMouseLeave={e => {
            if (!loading && input.trim()) e.currentTarget.style.background = "#1a6ee8";
          }}
        >↑</button>
      </div>

      <style>{`
        @keyframes blink {
          0%, 80%, 100% { opacity: 0.15; transform: scale(0.7); }
          40% { opacity: 1; transform: scale(1); }
        }
      `}</style>
    </div>
  );
}
