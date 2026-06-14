// @ts-nocheck
import { Fragment } from "react";
import ChartBlock from "./ChartBlock";

/**
 * Minimal markdown renderer tuned to what the LLM emits in chat replies.
 * Covers ATX headings (#…####), bold/italic, inline code, links, fenced
 * code blocks, and unordered + ordered lists. Not a full CommonMark — we
 * stay dep-free and only handle the patterns that actually show up.
 *
 * Why not react-markdown: the project intentionally ships with just
 * react + recharts. Adding a markdown lib pulls in remark + unified +
 * dozens of transitive deps for what is, in practice, a handful of
 * line-level patterns.
 */

const TOKEN_RE = /(\*\*[^*]+\*\*|\*[^*\n]+\*|`[^`]+`|\[[^\]]+\]\([^)]+\))/g;

function renderInline(text, keyPrefix = "") {
  if (!text) return null;
  const parts = text.split(TOKEN_RE);
  return parts.map((part, i) => {
    const key = `${keyPrefix}-${i}`;
    if (!part) return null;
    if (part.startsWith("**") && part.endsWith("**") && part.length > 4) {
      return <strong key={key}>{part.slice(2, -2)}</strong>;
    }
    if (part.startsWith("*") && part.endsWith("*") && part.length > 2) {
      return <em key={key}>{part.slice(1, -1)}</em>;
    }
    if (part.startsWith("`") && part.endsWith("`") && part.length > 2) {
      return (
        <code key={key} style={{
          fontFamily: "var(--font-mono)", fontSize: "0.92em",
          background: "var(--bg3)", padding: "1px 5px", borderRadius: 3,
          border: "1px solid var(--b0)",
        }}>{part.slice(1, -1)}</code>
      );
    }
    const link = part.match(/^\[([^\]]+)\]\(([^)]+)\)$/);
    if (link) {
      return (
        <a key={key} href={link[2]} target="_blank" rel="noreferrer"
          style={{ color: "#00B14F", textDecoration: "underline" }}>
          {link[1]}
        </a>
      );
    }
    return <Fragment key={key}>{part}</Fragment>;
  });
}

const headingStyle = (level) => {
  const sizes = { 1: 18, 2: 16, 3: 14, 4: 13 };
  const weights = { 1: 800, 2: 700, 3: 700, 4: 600 };
  return {
    fontFamily: "var(--font-display)",
    fontSize: sizes[level] || 13,
    fontWeight: weights[level] || 600,
    color: "var(--heading)",
    margin: level === 1 ? "10px 0 6px" : level === 2 ? "9px 0 5px" : "7px 0 4px",
    lineHeight: 1.3,
    letterSpacing: level <= 2 ? "-.01em" : "0",
  };
};

const paragraphStyle = { margin: "0 0 6px", lineHeight: 1.6 };
const listStyle = { margin: "2px 0 8px", paddingLeft: 22, lineHeight: 1.6 };
const codeBlockStyle = {
  fontFamily: "var(--font-mono)", fontSize: "0.88em",
  background: "var(--bg3)", border: "1px solid var(--b0)",
  borderRadius: 6, padding: "8px 10px",
  margin: "6px 0", whiteSpace: "pre-wrap", wordBreak: "break-word",
};

/* Parse the text line-by-line into block tokens. Lists are coalesced so
   consecutive `- item` lines become a single <ul>, etc. Fenced code blocks
   swallow lines until the closing ``` fence. */
function tokenize(text) {
  const lines = text.split("\n");
  const blocks = [];
  let i = 0;

  const pushPara = (buf) => {
    if (buf.length === 0) return;
    blocks.push({ type: "p", lines: buf.slice() });
  };

  while (i < lines.length) {
    const line = lines[i];

    // Fenced code block — capture the language tag so ```chart fences can
    // be rendered as an inline Recharts visualization (see ChartBlock).
    const fenceOpen = line.trim().match(/^```\s*([\w-]*)\s*$/);
    if (fenceOpen) {
      const lang = (fenceOpen[1] || "").toLowerCase();
      const codeLines = [];
      i++;
      while (i < lines.length && !/^```/.test(lines[i].trim())) {
        codeLines.push(lines[i]);
        i++;
      }
      i++; // skip closing fence
      blocks.push({ type: "code", lang, text: codeLines.join("\n") });
      continue;
    }

    // ATX heading (1–6 #, trimmed leading spaces)
    const hMatch = line.match(/^\s{0,3}(#{1,6})\s+(.+?)\s*#*\s*$/);
    if (hMatch) {
      blocks.push({ type: "h", level: hMatch[1].length, text: hMatch[2] });
      i++;
      continue;
    }

    // Unordered list (coalesce consecutive items)
    if (/^\s*[-*+]\s+/.test(line)) {
      const items = [];
      while (i < lines.length && /^\s*[-*+]\s+/.test(lines[i])) {
        items.push(lines[i].replace(/^\s*[-*+]\s+/, ""));
        i++;
      }
      blocks.push({ type: "ul", items });
      continue;
    }

    // Ordered list
    if (/^\s*\d+\.\s+/.test(line)) {
      const items = [];
      while (i < lines.length && /^\s*\d+\.\s+/.test(lines[i])) {
        items.push(lines[i].replace(/^\s*\d+\.\s+/, ""));
        i++;
      }
      blocks.push({ type: "ol", items });
      continue;
    }

    // Blank line → paragraph break
    if (line.trim() === "") {
      i++;
      continue;
    }

    // Otherwise: paragraph (consume until blank/list/heading/fence)
    const buf = [];
    while (
      i < lines.length &&
      lines[i].trim() !== "" &&
      !/^\s*[-*+]\s+/.test(lines[i]) &&
      !/^\s*\d+\.\s+/.test(lines[i]) &&
      !/^\s{0,3}#{1,6}\s+/.test(lines[i]) &&
      !/^```/.test(lines[i].trim())
    ) {
      buf.push(lines[i]);
      i++;
    }
    pushPara(buf);
  }
  return blocks;
}

export default function Markdown({ text }) {
  if (!text) return null;
  const blocks = tokenize(String(text));

  return (
    <div style={{ wordBreak: "break-word" }}>
      {blocks.map((b, idx) => {
        if (b.type === "h") {
          const tag = `h${Math.min(6, b.level)}`;
          const Tag = tag;
          return <Tag key={idx} style={headingStyle(b.level)}>{renderInline(b.text, `h${idx}`)}</Tag>;
        }
        if (b.type === "p") {
          // Lines inside a paragraph keep soft breaks
          return (
            <p key={idx} style={paragraphStyle}>
              {b.lines.map((ln, j) => (
                <Fragment key={j}>
                  {renderInline(ln, `p${idx}-${j}`)}
                  {j < b.lines.length - 1 ? <br/> : null}
                </Fragment>
              ))}
            </p>
          );
        }
        if (b.type === "ul") {
          return (
            <ul key={idx} style={listStyle}>
              {b.items.map((it, j) => (
                <li key={j}>{renderInline(it, `ul${idx}-${j}`)}</li>
              ))}
            </ul>
          );
        }
        if (b.type === "ol") {
          return (
            <ol key={idx} style={listStyle}>
              {b.items.map((it, j) => (
                <li key={j}>{renderInline(it, `ol${idx}-${j}`)}</li>
              ))}
            </ol>
          );
        }
        if (b.type === "code") {
          if (b.lang === "chart" || b.lang === "json-chart") {
            return <ChartBlock key={idx} raw={b.text}/>;
          }
          return <pre key={idx} style={codeBlockStyle}>{b.text}</pre>;
        }
        return null;
      })}
    </div>
  );
}
