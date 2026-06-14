import { LineChart, Line, XAxis, YAxis, Tooltip,
         ReferenceLine, ResponsiveContainer, Legend } from "recharts";

export default function BreakEvenChart({ projection, breakEvenMonth }) {
  return (
    <div style={{ background:"var(--bg2)", border:"1px solid var(--b0)", borderRadius:10, padding:"16px" }}>
      <div style={{ fontSize:10, color:"var(--t2)", letterSpacing:".1em", marginBottom:12 }}>
        CUMULATIVE REVENUE PER CUSTOMER VS CAC
      </div>
      <ResponsiveContainer width="100%" height={200}>
        <LineChart data={projection}>
          <XAxis dataKey="month" tick={{ fontSize:9, fill:"var(--t2)" }} axisLine={false} tickLine={false}/>
          <YAxis tick={{ fontSize:9, fill:"var(--t2)" }} axisLine={false} tickLine={false}/>
          <Tooltip contentStyle={{ background:"var(--bg2)", border:"1px solid var(--b0)", fontSize:11 }}/>
          <Legend wrapperStyle={{ fontSize:10, color:"var(--t2)" }}/>
          <Line type="monotone" dataKey="revenue" name="Cumulative Revenue" stroke="#00B14F" strokeWidth={2} dot={false}/>
          <Line type="monotone" dataKey="cac" name="CAC (recover this)" stroke="#FF3D5A" strokeWidth={1.5} strokeDasharray="5 5" dot={false}/>
          {breakEvenMonth > 0 && (
            <ReferenceLine x={`M${breakEvenMonth}`} stroke="#FFB020" strokeDasharray="3 3"
              label={{ value:"Break-even", position:"top", fontSize:9, fill:"#FFB020" }}/>
          )}
        </LineChart>
      </ResponsiveContainer>
    </div>
  );
}
