import { useEffect } from "react";
import CommandLayout from "./pages/microsoft/components/CommandLayout";
import LoginPage from "./pages/auth/LoginPage";
import SignupPage from "./pages/auth/SignupPage";
import { AuthProvider, useAuth } from "./context/AuthContext";
import { navigateTo, usePathname } from "./utils/navigation";

export default function App() {
  return (
    <AuthProvider>
      <AppRouter />
    </AuthProvider>
  );
}

function AppRouter() {
  const pathname = usePathname();
  const { user, isLoading, logout } = useAuth();

  useEffect(() => {
    if (isLoading) return;
    if (!user && pathname !== "/login" && pathname !== "/signup") {
      navigateTo("/login");
      return;
    }
    if (user && (pathname === "/login" || pathname === "/signup")) {
      navigateTo("/");
    }
  }, [isLoading, pathname, user]);

  if (isLoading) {
    return <div style={{ minHeight: "100vh", display: "grid", placeItems: "center", background: "#030b09", color: "#d4f5e2" }}>Loading...</div>;
  }

  if (!user) {
    return pathname === "/signup" ? <SignupPage /> : <LoginPage />;
  }

  return <CommandLayout onLogout={logout} userName={user.fullName} />;
}
