import { useEffect, useState } from "react";
import type { Auth, AuthMode } from "../shared/types/auth";

const AUTH_STORAGE_KEY = "platform-auth";

function readAuth(): Auth | null {
  const saved = sessionStorage.getItem(AUTH_STORAGE_KEY);
  return saved ? JSON.parse(saved) as Auth : null;
}

export function useAuthSession(showLogin: () => void) {
  const [auth, setAuth] = useState<Auth | null>(readAuth);
  const [mode, setMode] = useState<AuthMode>("login");

  useEffect(() => {
    const onUnauthorized = () => {
      sessionStorage.removeItem(AUTH_STORAGE_KEY);
      setAuth(null);
      setMode("login");
      showLogin();
    };

    window.addEventListener("platform:unauthorized", onUnauthorized);
    return () => window.removeEventListener("platform:unauthorized", onUnauthorized);
  }, [showLogin]);

  const completeLogin = (next: Auth) => {
    sessionStorage.setItem(AUTH_STORAGE_KEY, JSON.stringify(next));
    setAuth(next);
  };

  const logout = () => {
    sessionStorage.removeItem(AUTH_STORAGE_KEY);
    setAuth(null);
  };

  return { auth, mode, setMode, completeLogin, logout };
}
