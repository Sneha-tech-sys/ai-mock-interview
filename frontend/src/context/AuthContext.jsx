import { createContext, useCallback, useContext, useEffect, useMemo, useState } from "react";
import { api, refreshAccessToken, setAccessToken, setSessionExpiredHandler } from "../api/client";

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [loading, setLoading] = useState(true);

  // Restore the session from the refresh cookie on page load.
  useEffect(() => {
    setSessionExpiredHandler(() => setUser(null));
    let cancelled = false;
    (async () => {
      try {
        await refreshAccessToken();
        const { data } = await api.get("/auth/me");
        if (!cancelled) setUser(data);
      } catch {
        // Not logged in (or the session expired): show public pages.
      } finally {
        if (!cancelled) setLoading(false);
      }
    })();
    return () => {
      cancelled = true;
    };
  }, []);

  const startSession = useCallback(async (tokenResponse) => {
    setAccessToken(tokenResponse.access_token);
    const { data } = await api.get("/auth/me");
    setUser(data);
    return data;
  }, []);

  const login = useCallback(
    async (email, password) => {
      const { data } = await api.post("/auth/login", { email, password });
      return startSession(data);
    },
    [startSession],
  );

  const signup = useCallback(
    async (fullName, email, password) => {
      const { data } = await api.post("/auth/signup", { full_name: fullName || null, email, password });
      return startSession(data);
    },
    [startSession],
  );

  const logout = useCallback(async () => {
    try {
      await api.post("/auth/logout");
    } finally {
      setAccessToken(null);
      setUser(null);
    }
  }, []);

  const value = useMemo(() => ({ user, loading, login, signup, logout }), [user, loading, login, signup, logout]);
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used inside <AuthProvider>");
  return ctx;
}
