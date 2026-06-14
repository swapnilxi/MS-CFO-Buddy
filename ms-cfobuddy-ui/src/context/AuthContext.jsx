import { createContext, useCallback, useContext, useEffect, useMemo, useState } from "react";
import { navigateTo } from "../utils/navigation";

const USERS_KEY = "Microsoft_cfobuddy_users";
const SESSION_KEY = "Microsoft_cfobuddy_session";

const AuthContext = createContext(null);

function readJSON(key, fallback) {
  if (typeof window === "undefined") return fallback;
  try {
    const raw = window.localStorage.getItem(key);
    return raw ? JSON.parse(raw) : fallback;
  } catch {
    return fallback;
  }
}

function writeJSON(key, value) {
  if (typeof window === "undefined") return;
  window.localStorage.setItem(key, JSON.stringify(value));
}

function removeItem(key) {
  if (typeof window === "undefined") return;
  window.localStorage.removeItem(key);
}

function generateToken() {
  return typeof crypto !== "undefined" && typeof crypto.randomUUID === "function"
    ? crypto.randomUUID()
    : `${Date.now()}-${Math.random().toString(36).slice(2, 10)}`;
}

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [isLoading, setIsLoading] = useState(true);

  useEffect(() => {
    setUser(readJSON(SESSION_KEY, null));
    setIsLoading(false);
  }, []);

  const login = useCallback(async (email, password) => {
    const normalizedEmail = email.trim().toLowerCase();
    const users = readJSON(USERS_KEY, {});

    if (!normalizedEmail || !password.trim()) {
      return { success: false, error: "Please fill in all fields." };
    }

    if (!users[normalizedEmail]) {
      return { success: false, error: "No account found with this email. Please sign up." };
    }

    if (users[normalizedEmail].password !== password) {
      return { success: false, error: "Incorrect password. Please try again." };
    }

    const nextUser = {
      fullName: users[normalizedEmail].fullName,
      email: normalizedEmail,
      token: generateToken(),
    };

    writeJSON(SESSION_KEY, nextUser);
    setUser(nextUser);
    return { success: true };
  }, []);

  const signup = useCallback(async (fullName, email, password) => {
    const normalizedEmail = email.trim().toLowerCase();
    const trimmedName = fullName.trim();
    const users = readJSON(USERS_KEY, {});

    if (!trimmedName || !normalizedEmail || !password.trim()) {
      return { success: false, error: "Please fill in all fields." };
    }

    if (password.length < 6) {
      return { success: false, error: "Password must be at least 6 characters." };
    }

    if (users[normalizedEmail]) {
      return { success: false, error: "An account with this email already exists. Please log in." };
    }

    users[normalizedEmail] = { fullName: trimmedName, password };
    writeJSON(USERS_KEY, users);

    const nextUser = {
      fullName: trimmedName,
      email: normalizedEmail,
      token: generateToken(),
    };

    writeJSON(SESSION_KEY, nextUser);
    setUser(nextUser);
    return { success: true };
  }, []);

  const logout = useCallback(async () => {
    removeItem(SESSION_KEY);
    setUser(null);
    navigateTo("/login");
  }, []);

  const value = useMemo(() => ({ user, isLoading, login, signup, logout }), [user, isLoading, login, signup, logout]);

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth() {
  const context = useContext(AuthContext);
  if (!context) {
    throw new Error("useAuth must be used within AuthProvider");
  }
  return context;
}
