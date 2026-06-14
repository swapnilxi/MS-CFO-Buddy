// @ts-nocheck
import {
  ResponsiveContainer, CartesianGrid, Tooltip, Legend,
  LineChart, Line, BarChart, Bar, AreaChart, Area,
  PieChart, Pie, Cell, XAxis, YAxis,
} from "recharts";
import { C } from "./theme";

/**
 * Inline chart rendered from a ```chart fenced JSON block in an LLM reply.
 *
 * The Markdown renderer detects the fence, JSON.parses the body, and feeds
 * the resulting `spec` here. Schema mirrors what the system prompt tells
 * the LLM to emit (runtime.py → CHART_CONTRACT).
 *
 * Resilient by design: if the JSON is malformed or missing required fields,
 * we render a small inline notice instead of throwing — the surrounding text
 * is still useful even when the chart isn't.
 */

const PALETTE = [C.primary, C.pay, C.food, C.amber, "#9b6bff", "#00c8a0"];

const tickStyle = { fontFamily: C.fontMono, fontSize: 10, fill: C.t2 };
const axisStyle = { stroke: C.b1 };

function ErrorNotice({ message }) {
  return (
    <div style={{
      margin: "6px 0",
      padding: "8px 10px",
      background: `${C.red}10`,
      border: `1px solid ${C.red}33`,
      borderRadius: 6,
      fontFamily: C.fontMono, fontSize: 10, color: C.red,
      letterSpacing: ".04em",
    }}>
      CHART · {message}
    </div>
  );
}

function ChartShell({ title, children }) {
  return (
    <div style={{
      margin: "8px 0 6px",
      padding: "10px 10px 6px",
      background: C.bg1,
      border: `1px solid ${C.b0}`,
      borderRadius: 8,
    }}>
      {title && (
        <div style={{
          fontFamily: C.fontMono, fontSize: 10, color: C.t2,
          letterSpacing: ".1em", textTransform: "uppercase",
          padding: "0 2px 6px",
        }}>
          {title}
        </div>
      )}
      <div style={{ width: "100%", height: 220 }}>
        <ResponsiveContainer width="100%" height="100%">
          {children}
        </ResponsiveContainer>
      </div>
    </div>
  );
}

/* Convert {x:[...], series:[{name,data}]} into recharts-friendly row objects:
   [{ x:"Jan", Revenue:120, Cost:100 }, ...]                                  */
function toRows(spec) {
  const x = Array.isArray(spec.x) ? spec.x : [];
  const series = Array.isArray(spec.series) ? spec.series : [];
  return x.map((label, i) => {
    const row = { x: String(label) };
    for (const s of series) {
      const v = Array.isArray(s.data) ? s.data[i] : null;
      row[s.name || "value"] = typeof v === "number" ? v : Number(v) || 0;
    }
    return row;
  });
}

function validate(spec) {
  if (!spec || typeof spec !== "object") return "invalid spec";
  const type = spec.type;
  if (!["line", "bar", "area", "pie"].includes(type)) {
    return `unknown chart type "${type}"`;
  }
  const series = spec.series;
  if (!Array.isArray(series) || series.length === 0) return "no series provided";
  if (type === "pie") {
    const s = series[0];
    if (!Array.isArray(s.data) || s.data.length === 0) return "pie needs series[0].data";
    return null;
  }
  if (!Array.isArray(spec.x) || spec.x.length === 0) return "missing x axis";
  for (const s of series) {
    if (!Array.isArray(s.data)) return `series "${s.name||"?"}" missing data`;
    if (s.data.length !== spec.x.length) {
      return `series "${s.name||"?"}" length ≠ x length`;
    }
  }
  return null;
}

const tooltipStyle = {
  background: C.bg2,
  border: `1px solid ${C.b1}`,
  borderRadius: 6,
  fontFamily: C.fontUi, fontSize: 12, color: C.t0,
};

export default function ChartBlock({ raw }) {
  let spec;
  try {
    spec = typeof raw === "string" ? JSON.parse(raw) : raw;
  } catch (e) {
    return <ErrorNotice message={`JSON parse failed — ${e.message || "bad input"}`}/>;
  }

  const err = validate(spec);
  if (err) return <ErrorNotice message={err}/>;

  const { type, title, yLabel } = spec;
  const seriesNames = (spec.series || []).map((s, i) => s.name || `Series ${i+1}`);

  if (type === "pie") {
    const s0 = spec.series[0];
    const labels = Array.isArray(s0.labels) && s0.labels.length === s0.data.length
      ? s0.labels
      : (Array.isArray(spec.x) && spec.x.length === s0.data.length ? spec.x : s0.data.map((_,i)=>`#${i+1}`));
    const data = s0.data.map((v, i) => ({
      name: String(labels[i]),
      value: typeof v === "number" ? v : Number(v) || 0,
    }));
    return (
      <ChartShell title={title}>
        <PieChart>
          <Pie data={data} dataKey="value" nameKey="name"
               cx="50%" cy="50%" outerRadius="80%"
               stroke={C.bg1} strokeWidth={1}>
            {data.map((_, i) => (
              <Cell key={i} fill={PALETTE[i % PALETTE.length]}/>
            ))}
          </Pie>
          <Tooltip contentStyle={tooltipStyle}/>
          <Legend wrapperStyle={{ fontFamily: C.fontMono, fontSize: 10, color: C.t2 }}/>
        </PieChart>
      </ChartShell>
    );
  }

  const rows = toRows(spec);
  const stacked = !!spec.stacked;
  const commonAxes = (
    <>
      <CartesianGrid stroke={C.b0} strokeDasharray="3 3"/>
      <XAxis dataKey="x" tick={tickStyle} axisLine={axisStyle} tickLine={axisStyle}/>
      <YAxis tick={tickStyle} axisLine={axisStyle} tickLine={axisStyle}
             label={yLabel ? {
               value: yLabel, angle: -90, position: "insideLeft",
               style: { fontFamily: C.fontMono, fontSize: 10, fill: C.t3 },
             } : undefined}/>
      <Tooltip contentStyle={tooltipStyle}/>
      <Legend wrapperStyle={{ fontFamily: C.fontMono, fontSize: 10, color: C.t2 }}/>
    </>
  );

  if (type === "line") {
    return (
      <ChartShell title={title}>
        <LineChart data={rows} margin={{ top: 6, right: 14, bottom: 0, left: 0 }}>
          {commonAxes}
          {seriesNames.map((name, i) => (
            <Line key={name} type="monotone" dataKey={name}
                  stroke={PALETTE[i % PALETTE.length]}
                  strokeWidth={2} dot={{ r: 2 }} activeDot={{ r: 4 }}/>
          ))}
        </LineChart>
      </ChartShell>
    );
  }

  if (type === "area") {
    return (
      <ChartShell title={title}>
        <AreaChart data={rows} margin={{ top: 6, right: 14, bottom: 0, left: 0 }}>
          {commonAxes}
          {seriesNames.map((name, i) => (
            <Area key={name} type="monotone" dataKey={name}
                  stroke={PALETTE[i % PALETTE.length]}
                  fill={PALETTE[i % PALETTE.length]} fillOpacity={0.18}
                  stackId={stacked ? "s" : undefined}/>
          ))}
        </AreaChart>
      </ChartShell>
    );
  }

  // bar
  return (
    <ChartShell title={title}>
      <BarChart data={rows} margin={{ top: 6, right: 14, bottom: 0, left: 0 }}>
        {commonAxes}
        {seriesNames.map((name, i) => (
          <Bar key={name} dataKey={name}
               fill={PALETTE[i % PALETTE.length]}
               radius={[4, 4, 0, 0]}
               stackId={stacked ? "s" : undefined}/>
        ))}
      </BarChart>
    </ChartShell>
  );
}
