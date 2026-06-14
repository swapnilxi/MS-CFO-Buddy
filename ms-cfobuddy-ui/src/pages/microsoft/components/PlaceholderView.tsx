// @ts-nocheck
import React from "react";
import { C } from "./theme";

export default function PlaceholderView({ title, subtitle, icon, lines = [] }) {
  return (
    <div style={{
      padding: "22px 24px",
      display: "flex", flexDirection: "column", gap: 20,
      overflowY: "auto", height: "100%",
      color: C.t0, fontFamily: C.fontUi,
    }}>
      {/* Page title — UI_CONTEXT §3 (20px 800 #E8FFF2 + monospace meta) */}
      <div style={{ display: "flex", alignItems: "flex-start", gap: 12 }}>
        <div style={{
          width: 38, height: 38, borderRadius: 10,
          background: `${C.primary}22`, border: `1px solid ${C.primary}55`,
          display: "flex", alignItems: "center", justifyContent: "center",
          color: C.primary, flexShrink: 0,
          fontSize: 18,
        }}>{icon}</div>
        <div>
          <h1 style={{
            fontSize: 20, fontWeight: 800, color: C.heading,
            letterSpacing: "-.02em", lineHeight: 1.1,
          }}>{title}</h1>
          <p style={{
            fontFamily: C.fontMono, fontSize: 9, color: C.t2,
            letterSpacing: ".12em", marginTop: 4, textTransform: "uppercase",
          }}>{subtitle}</p>
        </div>
      </div>

      {/* Description card — KpiCard anatomy (border-top accent, bg2, b0) */}
      <div style={{
        background: C.bg2, border: `1px solid ${C.b0}`,
        borderTop: `2px solid ${C.primary}`,
        borderRadius: 10, padding: "14px 16px",
        display: "flex", flexDirection: "column", gap: 10,
      }}>
        <div style={{
          fontFamily: C.fontMono, fontSize: 9, color: C.t2,
          letterSpacing: ".12em", textTransform: "uppercase",
        }}>What this view does</div>
        <div style={{ display: "flex", flexDirection: "column", gap: 8 }}>
          {lines.map((l, i) => (
            <div key={i} style={{
              display: "flex", gap: 10, alignItems: "flex-start",
              fontSize: 13, lineHeight: 1.65, color: C.t1,
            }}>
              <span style={{
                color: C.primary, fontFamily: C.fontMono, fontSize: 11,
                lineHeight: 1.4, marginTop: 1,
              }}>›</span>
              <span>{l}</span>
            </div>
          ))}
        </div>
      </div>

      {/* Hint card — empty-state pattern (dashed border) */}
      <div style={{
        background: C.bg2, border: `1px dashed ${C.b1}`,
        borderRadius: 10, padding: "14px 16px",
        display: "flex", alignItems: "center", gap: 10,
      }}>
        <div style={{
          width: 7, height: 7, borderRadius: "50%", background: C.primary,
          boxShadow: `0 0 6px ${C.primary}`, flexShrink: 0,
        }}/>
        <span style={{
          fontFamily: C.fontMono, fontSize: 10, color: C.t2,
          letterSpacing: ".08em", textTransform: "uppercase",
        }}>
          Open the chat (right sidebar) and ask an agent to generate this view live.
        </span>
      </div>
    </div>
  );
}
