"use client";
import { LineChart, Line, XAxis, YAxis, Tooltip,
         ReferenceLine, ResponsiveContainer, Legend } from "recharts";

export default function BreakEvenChart({ projection, breakEvenMonth }) {
  return (
    <div style={{ background:"#081628", border:"1px solid #0d2240", borderRadius:10, padding:"16px" }}>
      <div style={{ fontSize:10, color:"#3a6490", letterSpacing:".1em", marginBottom:12 }}>
        CUMULATIVE REVENUE PER CUSTOMER VS CAC
      </div>
      <ResponsiveContainer width="100%" height={200}>
        <LineChart data={projection}>
          <XAxis dataKey="month" tick={{ fontSize:9, fill:"#3a6490" }} axisLine={false} tickLine={false}/>
          <YAxis tick={{ fontSize:9, fill:"#3a6490" }} axisLine={false} tickLine={false}/>
          <Tooltip contentStyle={{ background:"#081628", border:"1px solid #1a4080", fontSize:11 }}/>
          <Legend wrapperStyle={{ fontSize:10, color:"#7aaad4" }}/>
          <Line type="monotone" dataKey="revenue" name="Cumulative Revenue" stroke="#00e0b8" strokeWidth={2} dot={false}/>
          <Line type="monotone" dataKey="cac" name="CAC (recover this)" stroke="#ff3d5a" strokeWidth={1.5} strokeDasharray="5 5" dot={false}/>
          {breakEvenMonth > 0 && (
            <ReferenceLine x={`M${breakEvenMonth}`} stroke="#ffb020" strokeDasharray="3 3"
              label={{ value:"Break-even", position:"top", fontSize:9, fill:"#ffb020" }}/>
          )}
        </LineChart>
      </ResponsiveContainer>
    </div>
  );
}
