import { apiRequest } from './client';
import type {
  ChessColor,
  LobbyResponse,
  LobbyStatus,
  MoveCreatePayload,
  MoveMakeResponse,
  MoveResponse,
} from '../types/api';

export function createLobby(): Promise<LobbyResponse> {
  return apiRequest<LobbyResponse>('/api/lobbies', { method: 'POST' });
}

export function getWaitingLobbies(): Promise<LobbyResponse[]> {
  return apiRequest<LobbyResponse[]>('/api/lobbies', { method: 'GET' });
}

export function getMyLobbies(status?: LobbyStatus): Promise<LobbyResponse[]> {
  const qs = status ? `?status=${encodeURIComponent(status)}` : '';
  return apiRequest<LobbyResponse[]>(`/api/lobbies/my${qs}`, { method: 'GET' });
}

export function getLobby(lobbyId: string): Promise<LobbyResponse> {
  return apiRequest<LobbyResponse>(`/api/lobbies/${lobbyId}`, { method: 'GET' });
}

export function joinLobby(lobbyId: string, side: ChessColor | null = null): Promise<LobbyResponse> {
  return apiRequest<LobbyResponse>(`/api/lobbies/${lobbyId}/join`, {
    method: 'POST',
    body: { side },
  });
}

export function selectSide(lobbyId: string, side: ChessColor | null): Promise<LobbyResponse> {
  return apiRequest<LobbyResponse>(`/api/lobbies/${lobbyId}/side`, {
    method: 'POST',
    body: { side },
  });
}

export function setReady(lobbyId: string, ready: boolean): Promise<LobbyResponse> {
  return apiRequest<LobbyResponse>(`/api/lobbies/${lobbyId}/ready`, {
    method: 'POST',
    body: { ready },
  });
}

export function leaveLobby(lobbyId: string): Promise<LobbyResponse> {
  return apiRequest<LobbyResponse>(`/api/lobbies/${lobbyId}/leave`, {
    method: 'POST',
  });
}

export function resignLobby(lobbyId: string): Promise<LobbyResponse> {
  return apiRequest<LobbyResponse>(`/api/lobbies/${lobbyId}/resign`, {
    method: 'POST',
  });
}

export function makeMove(lobbyId: string, payload: MoveCreatePayload): Promise<MoveMakeResponse> {
  return apiRequest<MoveMakeResponse>(`/api/lobbies/${lobbyId}/moves`, {
    method: 'POST',
    body: payload,
  });
}

export function getLobbyMoves(lobbyId: string): Promise<MoveResponse[]> {
  return apiRequest<MoveResponse[]>(`/api/lobbies/${lobbyId}/moves`, {
    method: 'GET',
  });
}
