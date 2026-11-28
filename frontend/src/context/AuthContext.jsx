/**
 * AuthContext — provides authentication state and helpers
 * across the entire RetentionPilot AI application.
 */
import React, { useState, useCallback } from 'react';
import api from '../services/api';
import { AuthContext } from './useAuth';

const STORAGE_TOKEN = 'rp_token';
const STORAGE_USER  = 'rp_user';

export function AuthProvider({ children }) {
  const [user, setUser]       = useState(() => {
    try { return JSON.parse(localStorage.getItem(STORAGE_USER)); } catch { return null; }
  });
  const [token, setToken]     = useState(() => localStorage.getItem(STORAGE_TOKEN));
  const [loading, setLoading] = useState(false);
  const [error, setError]     = useState(null);

  /** Call the backend /api/auth/login endpoint */
  const login = useCallback(async (username, password) => {
    setLoading(true);
    setError(null);
    try {
      const data = await api.login(username, password);
      localStorage.setItem(STORAGE_TOKEN, data.access_token);
      const profile = { username, role: data.role, display_name: data.display_name };
      localStorage.setItem(STORAGE_USER, JSON.stringify(profile));
      setToken(data.access_token);
      setUser(profile);
      return { ok: true };
    } catch (err) {
      let msg;
      if (err.status === 401 || err.message?.includes('401') || err.message?.includes('Incorrect')) {
        msg = 'Invalid username or password.';
      } else if (err.status === 429 || err.status === 403 || (err.status && err.status >= 400)) {
        msg = err.message || `Authentication request failed (${err.status}).`;
      } else {
        msg = 'Could not connect to backend. Ensure the FastAPI server is running.';
      }
      setError(msg);
      return { ok: false, error: msg };
    } finally {
      setLoading(false);
    }
  }, []);

  const logout = useCallback(async () => {
    try { await api.logout(); } catch { /* ignore */ }
    localStorage.removeItem('rp_token');
    localStorage.removeItem('rp_user');
    setToken(null);
    setUser(null);
  }, []);

  const refreshSession = useCallback((partialUser = {}, newToken = null) => {
    if (newToken) {
      localStorage.setItem(STORAGE_TOKEN, newToken);
      setToken(newToken);
    }
    setUser((prev) => {
      const next = { ...(prev || {}), ...partialUser };
      localStorage.setItem(STORAGE_USER, JSON.stringify(next));
      return next;
    });
  }, []);

  const isAuthenticated = Boolean(token && user);
  const isAdmin         = user?.role === 'admin';

  return (
    <AuthContext.Provider value={{ user, token, loading, error, isAuthenticated, isAdmin, login, logout, refreshSession }}>
      {children}
    </AuthContext.Provider>
  );
}
