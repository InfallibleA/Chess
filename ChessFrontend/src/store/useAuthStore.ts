import { create } from 'zustand';
import {
  checkBackendHealth,
  fetchAuthProviders,
  fetchCurrentUser,
  loginUser,
  loginWithGoogleToken,
  logoutUser,
  registerUser,
} from '../api/auth';
import { ApiError, getStoredToken, setStoredToken } from '../api/client';
import type { UserResponse } from '../types/api';

export type GatewayStatus = 'checking' | 'online' | 'offline';

interface AuthState {
  token: string | null;
  user: UserResponse | null;
  loading: boolean;
  error: string | null;
  gatewayStatus: GatewayStatus;
  googleEnabled: boolean;
  googleClientId: string | null;
  hydrate: () => Promise<void>;
  login: (login: string, password: string) => Promise<boolean>;
  register: (login: string, password: string) => Promise<boolean>;
  loginWithGoogle: (idToken: string) => Promise<boolean>;
  logout: () => Promise<void>;
  clearError: () => void;
}

export const useAuthStore = create<AuthState>((set, get) => ({
  token: getStoredToken(),
  user: null,
  loading: false,
  error: null,
  gatewayStatus: 'checking',
  googleEnabled: false,
  googleClientId: null,

  hydrate: async () => {
    set({ gatewayStatus: 'checking' });
    try {
      await checkBackendHealth();
      set({ gatewayStatus: 'online' });
      try {
        const providers = await fetchAuthProviders();
        set({
          googleEnabled: providers.google_enabled,
          googleClientId: providers.google_client_id,
        });
      } catch {
        set({ googleEnabled: false, googleClientId: null });
      }
    } catch {
      set({ gatewayStatus: 'offline' });
    }

    const token = getStoredToken();
    if (!token) return;

    set({ loading: true, error: null });
    try {
      const user = await fetchCurrentUser(token);
      set({ token, user, loading: false, gatewayStatus: 'online' });
    } catch (err) {
      if (err instanceof ApiError && err.status === 401) {
        setStoredToken(null);
        set({ token: null, user: null, loading: false });
      } else {
        set({ loading: false });
      }
    }
  },

  login: async (login, password) => {
    set({ loading: true, error: null });
    try {
      const tokenRes = await loginUser({ login: login.trim(), password });
      setStoredToken(tokenRes.access_token);
      const user = await fetchCurrentUser(tokenRes.access_token);
      set({
        token: tokenRes.access_token,
        user,
        loading: false,
        gatewayStatus: 'online',
      });
      return true;
    } catch (err) {
      const message = err instanceof ApiError ? err.detail : 'Ошибка входа';
      set({ loading: false, error: message });
      return false;
    }
  },

  register: async (login, password) => {
    set({ loading: true, error: null });
    try {
      await registerUser({ login: login.trim(), password });
      const tokenRes = await loginUser({ login: login.trim(), password });
      setStoredToken(tokenRes.access_token);
      const user = await fetchCurrentUser(tokenRes.access_token);
      set({
        token: tokenRes.access_token,
        user,
        loading: false,
        gatewayStatus: 'online',
      });
      return true;
    } catch (err) {
      const message = err instanceof ApiError ? err.detail : 'Ошибка регистрации';
      set({ loading: false, error: message });
      return false;
    }
  },

  loginWithGoogle: async (idToken) => {
    set({ loading: true, error: null });
    try {
      const tokenRes = await loginWithGoogleToken(idToken);
      setStoredToken(tokenRes.access_token);
      const user = await fetchCurrentUser(tokenRes.access_token);
      set({
        token: tokenRes.access_token,
        user,
        loading: false,
        gatewayStatus: 'online',
      });
      return true;
    } catch (err) {
      const message = err instanceof ApiError ? err.detail : 'Ошибка входа через Google';
      set({ loading: false, error: message });
      return false;
    }
  },

  logout: async () => {
    const currentToken = get().token ?? getStoredToken();
    if (currentToken) {
      try {
        await logoutUser(currentToken);
      } catch {
        // Always clear local session even if server session already expired
      }
    }
    setStoredToken(null);
    set({ token: null, user: null, error: null });
  },

  clearError: () => set({ error: null }),
}));
