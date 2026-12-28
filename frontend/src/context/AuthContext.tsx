import React, { createContext, useCallback, useContext, useEffect, useState } from "react";
import { api } from "../api/endpoints";
import { getStoredToken, setStoredToken, tryRefreshAccessToken } from "../api/client";
import type { User } from "../types";

interface AuthContextValue {
  user: User | null;
  loading: boolean;
  login: (email: string, password: string, rememberMe?: boolean) => Promise<User>;
  register: (payload: {
    full_name: string;
    email: string;
    password: string;
    confirm_password: string;
    is_minor_consent_acknowledged?: boolean;
  }) => Promise<User>;
  logout: () => Promise<void>;
  refreshUser: () => Promise<void>;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export const AuthProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [user, setUser] = useState<User | null>(null);
  const [loading, setLoading] = useState(true);

  const refreshUser = useCallback(async () => {
    let token = getStoredToken();
    if (!token) {
      // Attempt to restore session silently from HttpOnly refresh cookie (Remember Me)
      token = await tryRefreshAccessToken();
    }
    if (!token) {
      setUser(null);
      setLoading(false);
      return;
    }
    try {
      const me = await api.me();
      setUser(me);
    } catch {
      setStoredToken(null);
      setUser(null);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    refreshUser();
  }, [refreshUser]);

  const login = async (email: string, password: string, rememberMe = false) => {
    const res = await api.login(email, password, rememberMe);
    setStoredToken(res.access_token, rememberMe);
    const me = await api.me();
    setUser(me);
    return me;
  };

  const register = async (payload: {
    full_name: string;
    email: string;
    password: string;
    confirm_password: string;
    is_minor_consent_acknowledged?: boolean;
  }) => {
    const res = await api.register(payload);
    setStoredToken(res.access_token, false);
    const me = await api.me();
    setUser(me);
    return me;
  };

  const logout = async () => {
    try {
      await api.logout();
    } catch {
      // ignore offline logout errors
    } finally {
      setStoredToken(null);
      setUser(null);
    }
  };

  return (
    <AuthContext.Provider value={{ user, loading, login, register, logout, refreshUser }}>
      {children}
    </AuthContext.Provider>
  );
};

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used inside AuthProvider");
  return ctx;
}
