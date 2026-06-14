import { useEffect, useMemo, useState } from "react";
import { useAuth } from "../../context/AuthContext";
import { navigateTo } from "../../utils/navigation";

function PasswordStrength({ password }) {
  const strength = useMemo(() => {
    let score = 0;
    if (password.length >= 6) score += 1;
    if (password.length >= 8) score += 1;
    if (/[A-Z]/.test(password)) score += 1;
    if (/[0-9]/.test(password)) score += 1;
    if (/[^A-Za-z0-9]/.test(password)) score += 1;
    return score;
  }, [password]);

  if (!password) return null;

  const labels = ["Very Weak", "Weak", "Fair", "Strong", "Very Strong"];
  const idx = Math.max(0, strength - 1);

  return (
    <div style={{ marginTop: 8 }}>
      <div style={{ display: "flex", gap: 4 }}>
        {[0, 1, 2, 3, 4].map((item) => (
          <div
            key={item}
            style={{
              height: 4,
              flex: 1,
              borderRadius: 999,
              background: item <= idx ? ["#D13438", "#FFB900", "#f59e0b", "#107C10", "#107C10"][idx] : "rgba(255,255,255,.08)",
            }}
          />
        ))}
      </div>
      <div style={{ marginTop: 6, fontSize: 11, color: idx <= 1 ? "#F1707B" : idx === 2 ? "#ffcf66" : "#107C10" }}>
        {labels[idx]}
      </div>
    </div>
  );
}

export default function SignupPage() {
  const { signup, user, isLoading } = useAuth();
  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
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

    if (!fullName.trim()) return setError("Please enter your full name.");
    if (!email.trim()) return setError("Please enter your email.");
    if (password.length < 6) return setError("Password must be at least 6 characters.");
    if (password !== confirmPassword) return setError("Passwords do not match.");

    setLoading(true);
    const result = await signup(fullName, email, password);
    setLoading(false);

    if (result.success) {
      navigateTo("/");
      return;
    }

    setError(result.error || "Signup failed.");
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
          <h1 style={styles.title}>Create Account</h1>
          <p style={styles.subtitle}>Join CFO Buddy today</p>
        </div>

        <form onSubmit={handleSubmit} style={{ display: "grid", gap: 14 }}>
          <label style={styles.field}>
            <span style={styles.label}>Full Name</span>
            <input value={fullName} onChange={(event) => setFullName(event.target.value)} placeholder="John Doe" style={styles.input} />
          </label>

          <label style={styles.field}>
            <span style={styles.label}>Email Address</span>
            <input value={email} onChange={(event) => setEmail(event.target.value)} type="email" placeholder="you@company.com" style={styles.input} autoComplete="email" />
          </label>

          <label style={styles.field}>
            <span style={styles.label}>Password</span>
            <div style={styles.inputWrap}>
              <input
                value={password}
                onChange={(event) => setPassword(event.target.value)}
                type={showPassword ? "text" : "password"}
                placeholder="Min 6 characters"
                style={{ ...styles.input, paddingRight: 64 }}
                autoComplete="new-password"
              />
              <button type="button" onClick={() => setShowPassword((value) => !value)} style={styles.iconButton}>
                {showPassword ? "Hide" : "Show"}
              </button>
            </div>
            <PasswordStrength password={password} />
          </label>

          <label style={styles.field}>
            <span style={styles.label}>Confirm Password</span>
            <input value={confirmPassword} onChange={(event) => setConfirmPassword(event.target.value)} type="password" placeholder="Re-enter password" style={styles.input} autoComplete="new-password" />
          </label>

          {error && <div style={styles.error}>{error}</div>}

          <button type="submit" disabled={loading} style={styles.primaryButton}>
            {loading ? "Creating account..." : "Create Account"}
          </button>
        </form>

        <button type="button" onClick={() => navigateTo("/login")} style={styles.linkButton}>
          Sign in instead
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
  card: { width: "min(100%, 460px)", position: "relative", zIndex: 1, borderRadius: 24, padding: 28, background: "rgba(27,27,31,.95)", border: "1px solid rgba(64,64,69,.85)", boxShadow: "0 24px 80px rgba(0,0,0,.45)" },
  logo: { width: 72, height: 72, margin: "0 auto", borderRadius: 20, display: "grid", placeItems: "center", fontSize: 28, fontWeight: 900, color: "#fff", background: "linear-gradient(135deg, #0078D4, #005A9E)" },
  title: { margin: "18px 0 6px", fontSize: 32, lineHeight: 1.05, letterSpacing: "-.03em", color: "#fff" },
  subtitle: { margin: 0, fontSize: 14, color: "#A0A0A0" },
  field: { display: "grid", gap: 8 },
  label: { fontSize: 13, fontWeight: 700, color: "#cce4ff" },
  inputWrap: { position: "relative", display: "flex", alignItems: "center", gap: 10, padding: "0 14px", borderRadius: 14, border: "1px solid rgba(64,64,69,.9)", background: "rgba(50,50,54,.85)" },
  input: { width: "100%", minWidth: 0, padding: "14px 14px", border: "1px solid rgba(64,64,69,.9)", borderRadius: 14, outline: "none", background: "rgba(50,50,54,.85)", color: "#fff", fontSize: 14 },
  iconButton: { position: "absolute", right: 12, border: "none", background: "transparent", color: "#A0A0A0", fontSize: 12, cursor: "pointer" },
  error: { borderRadius: 12, padding: "12px 14px", background: "rgba(209,52,56,.10)", border: "1px solid rgba(209,52,56,.20)", color: "#F1707B", fontSize: 13 },
  primaryButton: { width: "100%", marginTop: 4, border: "none", borderRadius: 14, padding: "14px 16px", background: "linear-gradient(135deg, #0078D4, #005A9E)", color: "#fff", fontWeight: 800, fontSize: 14, cursor: "pointer" },
  linkButton: { width: "100%", marginTop: 16, border: "1px solid rgba(255,255,255,.10)", borderRadius: 14, padding: "13px 16px", background: "rgba(255,255,255,.03)", color: "#E5E5E5", fontWeight: 700, fontSize: 14, cursor: "pointer" },
};
