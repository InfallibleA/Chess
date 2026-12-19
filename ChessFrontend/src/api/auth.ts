import { apiRequest } from './client';
import type {
  AuthProvidersResponse,
  LoginPayload,
  RegisterPayload,
  TokenResponse,
  UserResponse,
} from '../types/api';

export function registerUser(payload: RegisterPayload): Promise<UserResponse> {
  return apiRequest<UserResponse>('/api/auth/register', {
    method: 'POST',
    body: payload,
    token: null,
  });
}

export function loginUser(payload: LoginPayload): Promise<TokenResponse> {
  return apiRequest<TokenResponse>('/api/auth/login', {
    method: 'POST',
    body: payload,
    token: null,
  });
}

export function fetchAuthProviders(): Promise<AuthProvidersResponse> {
  return apiRequest<AuthProvidersResponse>('/api/auth/providers', {
    method: 'GET',
    token: null,
  });
}

export function loginWithGoogleToken(idToken: string): Promise<TokenResponse> {
  return apiRequest<TokenResponse>('/api/auth/google', {
    method: 'POST',
    body: { id_token: idToken },
    token: null,
  });
}

export function logoutUser(token?: string | null): Promise<void> {
  return apiRequest<void>('/api/auth/logout', {
    method: 'POST',
    token,
  });
}

export function fetchCurrentUser(token?: string | null): Promise<UserResponse> {
  return apiRequest<UserResponse>('/api/auth/me', {
    method: 'GET',
    token,
  });
}

export function checkBackendHealth(): Promise<{ status?: string }> {
  return apiRequest<{ status?: string }>('/health', {
    method: 'GET',
    token: null,
  });
}
