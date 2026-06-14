import { useState, useRef, useEffect } from "react";

/* ── Slider ranges (must stay in sync with SliderPanel.jsx) ────────── */
const PARAMS = {
  cac:    { label: "CAC",           min: 100,  max: 5000, prefix: "₹", suffix: ""  },
  arpu:   { label: "ARPU",         min: 100,  max: 5000, prefix: "₹", suffix: ""  },
  churn:  { label: "Monthly Churn", min: 0.5,  max: 15,   prefix: "",  suffix: "%" },
  margin: { label: "Gross Margin",  min: 10,   max: 95,   prefix: "",  suffix: "%" },
};

/* ── Natural-language value extractor ──────────────────────────────── */
function parseValues(text) {
  const t = text.toLowerCase();
  const found = {};
  const errors = [];

  // CAC
  const cacMatch = t.match(/(?:cac|acquisition\s*cost)[^₹\d]*[₹]?\s*(\d+(?:\.\d+)?)/i)
                || t.match(/[₹]\s*(\d+(?:\.\d+)?)\s*(?:cac|acquisition)/i);
  if (cacMatch) {
    const v = parseFloat(cacMatch[1]);
    if (v >= PARAMS.cac.min && v <= PARAMS.cac.max) found.cac = v;
    else errors.push(`CAC must be ₹${PARAMS.cac.min}–₹${PARAMS.cac.max}`);
  }

  // ARPU
  const arpuMatch = t.match(/(?:arpu|revenue\s*per\s*user)[^₹\d]*[₹]?\s*(\d+(?:\.\d+)?)/i)
                 || t.match(/[₹]\s*(\d+(?:\.\d+)?)\s*(?:arpu|revenue\s*per)/i);
  if (arpuMatch) {
    const v = parseFloat(arpuMatch[1]);
    if (v >= PARAMS.arpu.min && v <= PARAMS.arpu.max) found.arpu = v;
    else errors.push(`ARPU must be ₹${PARAMS.arpu.min}–₹${PARAMS.arpu.max}`);
  }

  // Churn
  const churnMatch = t.match(/churn[^0-9]*(\d+(?:\.\d+)?)\s*%?/i);
  if (churnMatch) {
    const v = parseFloat(churnMatch[1]);
    if (v >= PARAMS.churn.min && v <= PARAMS.churn.max) found.churn = v;
    else errors.push(`Churn must be ${PARAMS.churn.min}%–${PARAMS.churn.max}%`);
  }

  // Margin
  const marginMatch = t.match(/margin[^0-9]*(\d+(?:\.\d+)?)\s*%?/i);
  if (marginMatch) {
    const v = parseFloat(marginMatch[1]);
    if (v >= PARAMS.margin.min && v <= PARAMS.margin.max) found.margin = v;
    else errors.push(`Margin must be ${PARAMS.margin.min}%–${PARAMS.margin.max}%`);
  }

  return { found, errors };
}

/* ── Chatbot component ─────────────────────────────────────────────── */
export default function SimChatbot({ values, metrics, onChange }) {
  const [messages, setMessages] = useState([
    {
      role: "bot",
      text: "Type your simulation values here — e.g. **CAC 500, ARPU 400, Churn 3%, Margin 70%** — and I'll update the sliders and charts instantly.",
    },
  ]);
  const [input, setInput] = useState("");
  const scrollRef = useRef(null);

  useEffect(() => {
    if (scrollRef.current) {
      scrollRef.current.scrollTop = scrollRef.current.scrollHeight;
    }
  }, [messages]);

  const send = async () => {
    const txt = input.trim();
    if (!txt) return;
    setInput("");
    
    // 1. Add user message
    setMessages((m) => [...m, { role: "user", text: txt }]);

    // 2. Parse values instantly
    const { found, errors } = parseValues(txt);
    const keys = Object.keys(found);

    // 3. Apply values to sliders
    for (const [key, val] of Object.entries(found)) {
      onChange(key, val);
    }

    const updated = { ...values, ...found };
    const cc = (updated.churn || values.churn) / 100;
    const mm = (updated.margin || values.margin) / 100;
    const arpu = updated.arpu || values.arpu;
    const cac = updated.cac || values.cac;
    const ltv = cc > 0 ? (arpu * mm) / cc : 0;
    const ratio = cac > 0 ? ltv / cac : 0;
    const payback = arpu * mm > 0 ? cac / (arpu * mm) : 0;

    let beMonth = 0;
    for (let i = 1; i <= 18; i++) {
      const surviving = Math.pow(1 - cc, i);
      const cumRev = cc > 0
        ? arpu * mm * ((1 - surviving) / cc)
        : arpu * mm * i;
      if (cumRev >= cac) { beMonth = i; break; }
    }

    // Prepare extraction confirmation
    const lines = [];
    if (keys.length > 0) {
      lines.push("✅ **Updated:**");
      for (const k of keys) {
        const p = PARAMS[k];
        lines.push(`• ${p.label}: ${p.prefix}${found[k]}${p.suffix}`);
      }
      lines.push("");
      lines.push("📊 **Results:**");
      lines.push(`• LTV: ₹${ltv.toFixed(0)}`);
      lines.push(`• LTV:CAC: ${ratio.toFixed(2)}x ${ratio >= 3 ? "✓" : "⚠"}`);
      lines.push(`• Payback: ${payback.toFixed(1)} mo ${payback <= 12 ? "✓" : "⚠"}`);
      lines.push(`• Break-even: ${beMonth > 0 ? `M${beMonth}` : "Never"}`);
      lines.push("");
    }
    if (errors.length > 0) {
      lines.push("⚠️ **Out of range:**");
      for (const e of errors) lines.push(`• ${e}`);
      lines.push("");
    }

    // 4. Show loading state
    setMessages((m) => [...m, { role: "bot", text: lines.join("\n") + (lines.length > 0 ? "\n" : "") + "Thinking..." }]);

    // 5. Ask DeepSeek API (stateless)
    try {
      const contextStr = `[System Context: Financial Simulation. Current metrics -> CAC: ₹${cac}, ARPU: ₹${arpu}, Churn: ${(cc*100).toFixed(1)}%, Margin: ${(mm*100).toFixed(1)}%, LTV: ₹${ltv.toFixed(0)}, Payback: ${payback.toFixed(1)}mo, Break-even: M${beMonth}]`;
      const payload = {
        message: `${contextStr}\n\nUser Question/Input: ${txt}`,
        agents: ["financial_strategist"],
        stateless: true
      };

      const res = await fetch(`${import.meta.env.VITE_API_URL || "http://127.0.0.1:8000"}/chat`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload)
      });
      const data = await res.json();
      
      let answer = data.response || "";
      // Strip out the "### 🧭 Financial Strategist" header if the backend adds it
      answer = answer.replace(/### 🧭 Financial Strategist\s*/, "").trim();

      setMessages(m => {
        const next = [...m];
        next[next.length - 1] = { role: "bot", text: lines.join("\n") + (lines.length > 0 ? "\n---\n" : "") + answer };
        return next;
      });
    } catch (e) {
      setMessages(m => {
        const next = [...m];
        next[next.length - 1] = { role: "bot", text: lines.join("\n") + (lines.length > 0 ? "\n---\n" : "") + "⚠️ Could not reach the backend AI." };
        return next;
      });
    }
  };

  const onKey = (e) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      send();
    }
  };

  /* ── Simple inline markdown: bold + newlines ─────────────────────── */
  const renderText = (txt) => {
    return txt.split("\n").map((line, i) => (
      <div key={i} style={{ minHeight: line === "" ? 6 : undefined }}>
        {line.split(/(\*\*.*?\*\*)/g).map((seg, j) =>
          seg.startsWith("**") && seg.endsWith("**") ? (
            <strong key={j} style={{ color: "var(--heading)", fontWeight: 600 }}>
              {seg.slice(2, -2)}
            </strong>
          ) : (
            <span key={j}>{seg}</span>
          )
        )}
      </div>
    ));
  };

  return (
    <div
      style={{
        background: "var(--bg2)",
        border: "1px solid var(--b0)",
        borderLeft: "3px solid #00B14F",
        borderRadius: 10,
        display: "flex",
        flexDirection: "column",
        overflow: "hidden",
      }}
    >
      {/* Header */}
      <div
        style={{
          padding: "10px 14px 8px",
          borderBottom: "1px solid var(--b0)",
          display: "flex",
          alignItems: "center",
          gap: 8,
        }}
      >
        <span style={{ fontSize: 14 }}>💬</span>
        <span
          style={{
            fontFamily: "var(--mono)",
            fontSize: 10,
            color: "#00B14F",
            letterSpacing: ".1em",
            textTransform: "uppercase",
            fontWeight: 600,
          }}
        >
          Quick Input
        </span>
        <span
          style={{
            marginLeft: "auto",
            fontFamily: "var(--mono)",
            fontSize: 9,
            color: "var(--t3)",
            letterSpacing: ".06em",
          }}
        >
          TYPE VALUES → AUTO-SYNC
        </span>
      </div>

      {/* Messages */}
      <div
        ref={scrollRef}
        style={{
          flex: 1,
          padding: "10px 12px",
          overflowY: "auto",
          maxHeight: 160,
          display: "flex",
          flexDirection: "column",
          gap: 8,
        }}
      >
        {messages.map((msg, i) => (
          <div
            key={i}
            style={{
              alignSelf: msg.role === "user" ? "flex-end" : "flex-start",
              maxWidth: "96%",
              padding: "8px 11px",
              borderRadius:
                msg.role === "user"
                  ? "10px 10px 2px 10px"
                  : "2px 10px 10px 10px",
              background: msg.role === "user" ? "var(--bg3)" : "var(--bg1)",
              border: `1px solid ${msg.role === "user" ? "var(--b1)" : "var(--b0)"}`,
              borderLeft:
                msg.role === "user"
                  ? "1px solid var(--b1)"
                  : "2px solid #00B14F",
              fontSize: 11.5,
              lineHeight: 1.55,
              color: "var(--t0)",
              fontFamily: "var(--font-ui, sans-serif)",
            }}
          >
            {renderText(msg.text)}
          </div>
        ))}
      </div>

      {/* Input */}
      <div
        style={{
          padding: "8px 10px",
          borderTop: "1px solid var(--b0)",
          display: "flex",
          gap: 6,
          alignItems: "center",
        }}
      >
        <input
          value={input}
          onChange={(e) => setInput(e.target.value)}
          onKeyDown={onKey}
          placeholder="CAC 500, ARPU 400, Churn 3%, Margin 70%"
          style={{
            flex: 1,
            background: "var(--bg1)",
            border: "1px solid var(--b0)",
            borderRadius: 6,
            padding: "7px 10px",
            fontSize: 11.5,
            fontFamily: "var(--font-ui, sans-serif)",
            color: "var(--t0)",
            outline: "none",
          }}
          onFocus={(e) => (e.target.style.borderColor = "var(--b2)")}
          onBlur={(e) => (e.target.style.borderColor = "var(--b0)")}
        />
        <button
          onClick={send}
          disabled={!input.trim()}
          style={{
            width: 32,
            height: 32,
            borderRadius: 6,
            border: "none",
            background: input.trim() ? "#00B14F" : "var(--bg3)",
            color: input.trim() ? "#0a0f18" : "var(--t3)",
            cursor: input.trim() ? "pointer" : "default",
            display: "flex",
            alignItems: "center",
            justifyContent: "center",
            fontSize: 14,
            transition: "all .15s",
            flexShrink: 0,
          }}
          title="Send"
        >
          ↑
        </button>
      </div>
    </div>
  );
}
