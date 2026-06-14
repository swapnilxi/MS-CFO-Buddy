import TermHelp from "./TermHelp";

const SLIDERS = [
  { key:"cac",    label:"CAC",           min:100,  max:5000, step:50,  prefix:"₹", suffix:""  },
  { key:"arpu",   label:"ARPU / month",  min:100,  max:5000, step:50,  prefix:"₹", suffix:""  },
  { key:"churn",  label:"Monthly Churn", min:0.5,  max:15,   step:0.1, prefix:"",  suffix:"%" },
  { key:"margin", label:"Gross Margin",  min:10,   max:95,   step:1,   prefix:"",  suffix:"%" },
];

export default function SliderPanel({ values, onChange }) {
  return (
    <div style={{ display:"flex", flexDirection:"column", gap:20 }}>
      {SLIDERS.map(({ key, label, min, max, step, prefix, suffix }) => (
        <div key={key}>
          <div style={{ display:"flex", justifyContent:"space-between", marginBottom:6 }}>
            <TermHelp label={label} style={{ fontSize:12, color:"var(--t1)" }} />
            <span style={{ fontFamily:"monospace", fontSize:13, color:"var(--t0)" }}>
              {prefix}{values[key]}{suffix}
            </span>
          </div>
          <input
            type="range"
            min={min} max={max} step={step}
            value={values[key]}
            onChange={e => onChange(key, +e.target.value)}
            style={{ width:"100%", accentColor:"#00B14F" }}
          />
          <div style={{ display:"flex", justifyContent:"space-between", fontSize:10, color:"var(--t2)", marginTop:2 }}>
            <span>{prefix}{min}{suffix}</span>
            <span>{prefix}{max}{suffix}</span>
          </div>
        </div>
      ))}
    </div>
  );
}
