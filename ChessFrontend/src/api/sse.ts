import { apiUrl } from './client';
import type { LobbyEventType, LobbySsePayload } from '../types/api';

const SSE_EVENT_TYPES: LobbyEventType[] = [
  'snapshot',
  'player_joined',
  'player_left',
  'side_changed',
  'ready_changed',
  'game_started',
  'move',
  'resigned',
  'player_disconnected',
  'player_reconnected',
  'lobby_closed',
];

export interface LobbyStreamHandlers {
  onOpen?: () => void;
  onError?: () => void;
  onEvent: (type: LobbyEventType, payload: LobbySsePayload) => void;
}

/**
 * Opens an authenticated Server-Sent Events stream for a lobby via API-Gateway:
 * GET /api/lobbies/{lobby_id}/events?token=<jwt>
 */
export function subscribeLobbyEvents(
  lobbyId: string,
  token: string,
  handlers: LobbyStreamHandlers,
): () => void {
  const url = apiUrl(`/api/lobbies/${lobbyId}/events?token=${encodeURIComponent(token)}`);
  const source = new EventSource(url);

  source.onopen = () => {
    handlers.onOpen?.();
  };

  source.onerror = () => {
    handlers.onError?.();
  };

  for (const eventType of SSE_EVENT_TYPES) {
    source.addEventListener(eventType, (evt) => {
      const msg = evt as MessageEvent<string>;
      try {
        const parsed = JSON.parse(msg.data) as LobbySsePayload;
        handlers.onEvent(eventType, parsed);
      } catch {
        // Ignore malformed SSE chunks
      }
    });
  }

  return () => {
    source.close();
  };
}
