import { apiRequest } from './client';
import type { LoginPayload, RegisterPayload, TokenResponse, UserResponse } from '../types/api';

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
