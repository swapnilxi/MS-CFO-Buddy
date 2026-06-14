import { useEffect, useState } from "react";
import { useAuth } from "../../context/AuthContext";
import { navigateTo } from "../../utils/navigation";

function Icon({ children }) {
  return (
    <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      {children}
    </svg>
  );
}

export default function LoginPage() {
  const { login, user, isLoading } = useAuth();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [error, setError] = useState(null);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    if (!isLoading && user) {
      navigateTo("/");
    }
  }, [user, isLoading]);

  const handleSubmit = async (event) => {
    event.preventDefault();
    setError(null);
    setLoading(true);
    const result = await login(email, password);
    setLoading(false);

    if (result.success) {
      navigateTo("/");
      return;
    }

    setError(result.error || "Login failed.");
  };

  if (isLoading) {
    return <div style={styles.center}>Loading...</div>;
  }

  if (user) return null;

  return (
    <div style={styles.page}>
      <div style={styles.orbA} />
      <div style={styles.orbB} />
      <div style={styles.card}>
        <div style={{ textAlign: "center", marginBottom: 28 }}>
          <div style={styles.logo}>C</div>
          <h1 style={styles.title}>Welcome Back</h1>
          <p style={styles.subtitle}>Sign in to CFO Buddy</p>
        </div>

        <form onSubmit={handleSubmit} style={{ display: "grid", gap: 16 }}>
          <label style={styles.field}>
            <span style={styles.label}>Email Address</span>
            <div style={styles.inputWrap}>
              <Icon>
                <rect x="3" y="5" width="18" height="14" rx="2" />
                <path d="m3 7 9 6 9-6" />
              </Icon>
              <input
                type="email"
                value={email}
                onChange={(event) => setEmail(event.target.value)}
                placeholder="you@company.com"
                style={styles.input}
                autoComplete="email"
              />
            </div>
          </label>

          <label style={styles.field}>
            <span style={styles.label}>Password</span>
            <div style={styles.inputWrap}>
              <Icon>
                <rect x="4" y="11" width="16" height="9" rx="2" />
                <path d="M8 11V8a4 4 0 0 1 8 0v3" />
              </Icon>
              <input
                type={showPassword ? "text" : "password"}
                value={password}
                onChange={(event) => setPassword(event.target.value)}
                placeholder="Enter your password"
                style={{ ...styles.input, paddingRight: 44 }}
                autoComplete="current-password"
              />
              <button type="button" onClick={() => setShowPassword((value) => !value)} style={styles.iconButton}>
                {showPassword ? "Hide" : "Show"}
              </button>
            </div>
          </label>

          {error && <div style={styles.error}>{error}</div>}

          <button type="submit" disabled={loading} style={styles.primaryButton}>
            {loading ? "Signing in..." : "Sign In"}
          </button>
        </form>

        <button type="button" onClick={() => navigateTo("/signup")} style={styles.linkButton}>
          Create an account
        </button>
      </div>
    </div>
  );
}

const styles = {
  center: { minHeight: "100vh", display: "grid", placeItems: "center", background: "#1B1B1F", color: "#E5E5E5" },
  page: {
    minHeight: "100vh",
    display: "grid",
    placeItems: "center",
    background: "radial-gradient(circle at top, rgba(0,120,212,.12), transparent 35%), #1B1B1F",
    color: "#E5E5E5",
    padding: 24,
    position: "relative",
    overflow: "hidden",
  },
  orbA: { position: "absolute", inset: "10% auto auto 10%", width: 240, height: 240, borderRadius: "50%", background: "rgba(0,120,212,.12)", filter: "blur(18px)" },
  orbB: { position: "absolute", inset: "auto 8% 12% auto", width: 280, height: 280, borderRadius: "50%", background: "rgba(135,100,184,.10)", filter: "blur(20px)" },
  card: { width: "min(100%, 440px)", position: "relative", zIndex: 1, borderRadius: 24, padding: 28, background: "rgba(27,27,31,.95)", border: "1px solid rgba(64,64,69,.85)", boxShadow: "0 24px 80px rgba(0,0,0,.45)" },
  logo: { width: 72, height: 72, margin: "0 auto", borderRadius: 20, display: "grid", placeItems: "center", fontSize: 28, fontWeight: 900, color: "#fff", background: "linear-gradient(135deg, #0078D4, #005A9E)" },
  title: { margin: "18px 0 6px", fontSize: 32, lineHeight: 1.05, letterSpacing: "-.03em", color: "#fff" },
  subtitle: { margin: 0, fontSize: 14, color: "#A0A0A0" },
  field: { display: "grid", gap: 8 },
  label: { fontSize: 13, fontWeight: 700, color: "#cce4ff" },
  inputWrap: { position: "relative", display: "flex", alignItems: "center", gap: 10, padding: "0 14px", borderRadius: 14, border: "1px solid rgba(64,64,69,.9)", background: "rgba(50,50,54,.85)" },
  input: { width: "100%", minWidth: 0, padding: "14px 0", border: "none", outline: "none", background: "transparent", color: "#fff", fontSize: 14 },
  iconButton: { position: "absolute", right: 12, border: "none", background: "transparent", color: "#A0A0A0", fontSize: 12, cursor: "pointer" },
  error: { borderRadius: 12, padding: "12px 14px", background: "rgba(209,52,56,.10)", border: "1px solid rgba(209,52,56,.20)", color: "#F1707B", fontSize: 13 },
  primaryButton: { width: "100%", marginTop: 4, border: "none", borderRadius: 14, padding: "14px 16px", background: "linear-gradient(135deg, #0078D4, #005A9E)", color: "#fff", fontWeight: 800, fontSize: 14, cursor: "pointer" },
  linkButton: { width: "100%", marginTop: 16, border: "1px solid rgba(255,255,255,.10)", borderRadius: 14, padding: "13px 16px", background: "rgba(255,255,255,.03)", color: "#E5E5E5", fontWeight: 700, fontSize: 14, cursor: "pointer" },
};
