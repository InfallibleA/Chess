import { Chess } from 'chess.js';
import type { Key } from '@lichess-org/chessground/types';
import { create } from 'zustand';
import { ApiError } from '../api/client';
import {
  createLobby,
  getLobby,
  getLobbyMoves,
  getMyLobbies,
  getWaitingLobbies,
  joinLobby,
  leaveLobby,
  makeMove,
  resignLobby,
  selectSide,
  setReady,
} from '../api/lobbies';
import { subscribeLobbyEvents } from '../api/sse';
import { pickSimpleBotMove, promotionToChessJs } from '../lib/chess-helpers';
import { playTactileSound } from '../lib/sound';
import type {
  ChessColor,
  DisconnectTimer,
  LobbyResponse,
  MoveResponse,
  PromotionPiece,
} from '../types/api';
import { useAuthStore } from './useAuthStore';
import { useThemeStore } from './useThemeStore';

export type AppMode = 'online' | 'sandbox';
export type SseStatus = 'disconnected' | 'connecting' | 'connected' | 'error';

const STARTING_FEN = 'rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1';
const ACTIVE_LOBBY_STORAGE_KEY = 'chess_active_lobby_id';

let unsubscribeSse: (() => void) | null = null;
let botTimer: number | null = null;

function saveActiveLobbyId(id: string | null): void {
  try {
    if (id) sessionStorage.setItem(ACTIVE_LOBBY_STORAGE_KEY, id);
    else sessionStorage.removeItem(ACTIVE_LOBBY_STORAGE_KEY);
  } catch {
    // Ignore storage errors
  }
}

export function getSavedActiveLobbyId(): string | null {
  try {
    return sessionStorage.getItem(ACTIVE_LOBBY_STORAGE_KEY);
  } catch {
    return null;
  }
}

interface GameState {
  mode: AppMode;
  flipped: boolean;

  // Online Lobby & SSE state
  waitingLobbies: LobbyResponse[];
  myLobbies: LobbyResponse[];
  activeLobby: LobbyResponse | null;
  serverMoves: MoveResponse[];
  disconnectTimers: DisconnectTimer[];
  lobbyNotice: string | null;
  sseStatus: SseStatus;
  busy: boolean;
  error: string | null;

  // Local Sandbox state (works offline without Docker/Backend)
  sandboxFen: string;
  sandboxHistory: string[];
  sandboxFens: string[];
  sandboxLastMove: [Key, Key] | null;
  sandboxVsBot: boolean;
  sandboxBotThinking: boolean;

  setMode: (mode: AppMode) => void;
  toggleFlip: () => void;
  clearError: () => void;
  clearLobbyNotice: () => void;

  // Online actions
  refreshLobbies: () => Promise<void>;
  createAndOpenLobby: () => Promise<void>;
  openLobby: (lobbyId: string, shouldJoin?: boolean) => Promise<void>;
  closeActiveLobby: () => void;
  prepareForLogout: () => Promise<void>;
  pickSide: (side: ChessColor | null) => Promise<void>;
  toggleReady: (ready: boolean) => Promise<void>;
  leaveCurrentLobby: () => Promise<void>;
  resignCurrentLobby: () => Promise<void>;
  submitOnlineMove: (from: Key, to: Key, promotion?: PromotionPiece | null) => Promise<boolean>;

  // Sandbox actions
  makeSandboxMove: (from: Key, to: Key, promotion?: PromotionPiece | null) => boolean;
  undoSandbox: () => void;
  resetSandbox: () => void;
  toggleSandboxBot: () => void;
}

function stopSse(): void {
  if (unsubscribeSse) {
    unsubscribeSse();
    unsubscribeSse = null;
  }
}

export const useGameStore = create<GameState>((set, get) => ({
  mode: 'online',
  flipped: false,

  waitingLobbies: [],
  myLobbies: [],
  activeLobby: null,
  serverMoves: [],
  disconnectTimers: [],
  lobbyNotice: null,
  sseStatus: 'disconnected',
  busy: false,
  error: null,

  sandboxFen: STARTING_FEN,
  sandboxHistory: [],
  sandboxFens: [STARTING_FEN],
  sandboxLastMove: null,
  sandboxVsBot: true,
  sandboxBotThinking: false,

  setMode: (mode) => {
    if (mode === 'sandbox') {
      stopSse();
      set({ mode, sseStatus: 'disconnected', disconnectTimers: [], error: null });
    } else {
      set({ mode, error: null });
    }
  },

  toggleFlip: () => set((s) => ({ flipped: !s.flipped })),
  clearError: () => set({ error: null }),
  clearLobbyNotice: () => set({ lobbyNotice: null }),

  refreshLobbies: async () => {
    if (!useAuthStore.getState().token) return;
    set({ busy: true, error: null });
    try {
      const [waitingLobbies, myLobbies] = await Promise.all([
        getWaitingLobbies(),
        getMyLobbies(),
      ]);
      set({ waitingLobbies, myLobbies, busy: false });
    } catch (err) {
      if (err instanceof ApiError && err.status === 401) {
        stopSse();
        saveActiveLobbyId(null);
        await useAuthStore.getState().logout();
        set({ activeLobby: null, serverMoves: [], disconnectTimers: [], busy: false });
        return;
      }
      const msg = err instanceof ApiError ? err.detail : 'Не удалось загрузить лобби';
      set({ busy: false, error: msg });
    }
  },

  createAndOpenLobby: async () => {
    set({ busy: true, error: null, lobbyNotice: null });
    try {
      const lobby = await createLobby();
      set({ busy: false });
      await get().openLobby(lobby.id, false);
      void get().refreshLobbies();
    } catch (err) {
      const msg = err instanceof ApiError ? err.detail : 'Не удалось создать лобби';
      set({ busy: false, error: msg });
    }
  },

  openLobby: async (lobbyId, shouldJoin = false) => {
    const token = useAuthStore.getState().token;
    if (!token) return;

    stopSse();
    set({ busy: true, error: null, lobbyNotice: null, disconnectTimers: [], sseStatus: 'connecting' });

    try {
      const lobby = shouldJoin ? await joinLobby(lobbyId, null) : await getLobby(lobbyId);
      const moves = await getLobbyMoves(lobbyId);

      const userId = useAuthStore.getState().user?.id;
      const autoFlip = Boolean(userId && lobby.player_black_id === userId);

      saveActiveLobbyId(lobby.status === 'finished' ? null : lobby.id);
      set({
        activeLobby: lobby,
        serverMoves: moves,
        flipped: autoFlip,
        busy: false,
      });

      unsubscribeSse = subscribeLobbyEvents(lobbyId, token, {
        onOpen: () => set({ sseStatus: 'connected' }),
        onError: () => set({ sseStatus: 'error' }),
        onEvent: (eventType, payload) => {
          const soundOn = useThemeStore.getState().soundEnabled;
          const prevStatus = get().activeLobby?.status;

          if (eventType === 'lobby_closed') {
            stopSse();
            saveActiveLobbyId(null);
            playTactileSound('check', soundOn);
            set({
              activeLobby: null,
              serverMoves: [],
              disconnectTimers: [],
              sseStatus: 'disconnected',
              lobbyNotice: payload.message || 'Лобби было закрыто.',
            });
            void get().refreshLobbies();
            return;
          }

          set((state) => {
            let nextMoves = state.serverMoves;
            if (payload.move) {
              const exists = state.serverMoves.some((m) => m.id === payload.move?.id);
              if (!exists) nextMoves = [...state.serverMoves, payload.move];
            }
            const nextTimers =
              payload.disconnect_timers !== undefined ? payload.disconnect_timers : state.disconnectTimers;

            if (payload.lobby.status === 'finished') {
              saveActiveLobbyId(null);
            }

            return {
              activeLobby: payload.lobby,
              serverMoves: nextMoves,
              disconnectTimers: payload.lobby.status === 'finished' ? [] : nextTimers,
              sseStatus: 'connected',
            };
          });

          if (eventType === 'game_started' && prevStatus !== 'active') {
            playTactileSound('start', soundOn);
          } else if (eventType === 'player_disconnected') {
            playTactileSound('check', soundOn);
          } else if (eventType === 'player_reconnected') {
            playTactileSound('click', soundOn);
          } else if (eventType === 'move' && payload.move) {
            if (payload.move.is_check || payload.move.is_checkmate) {
              playTactileSound('check', soundOn);
            } else if (
              payload.move.move_type === 'capture' ||
              payload.move.move_type === 'en_passant' ||
              payload.move.move_type === 'capture_promotion'
            ) {
              playTactileSound('capture', soundOn);
            } else {
              playTactileSound('move', soundOn);
            }
          }
        },
      });
    } catch (err) {
      saveActiveLobbyId(null);
      const msg = err instanceof ApiError ? err.detail : 'Не удалось открыть лобби';
      set({ busy: false, sseStatus: 'error', error: msg });
    }
  },

  closeActiveLobby: () => {
    stopSse();
    saveActiveLobbyId(null);
    set({
      activeLobby: null,
      serverMoves: [],
      disconnectTimers: [],
      sseStatus: 'disconnected',
      error: null,
    });
    void get().refreshLobbies();
  },

  prepareForLogout: async () => {
    const lobby = get().activeLobby;
    stopSse();
    saveActiveLobbyId(null);
    if (lobby && lobby.status === 'waiting') {
      try {
        await leaveLobby(lobby.id);
      } catch {
        // Ignore if lobby was already closed
      }
    }
    set({
      activeLobby: null,
      serverMoves: [],
      disconnectTimers: [],
      waitingLobbies: [],
      myLobbies: [],
      sseStatus: 'disconnected',
      lobbyNotice: null,
      error: null,
    });
  },

  pickSide: async (side) => {
    const lobby = get().activeLobby;
    if (!lobby) return;
    set({ busy: true, error: null });
    try {
      const updated = await selectSide(lobby.id, side);
      const userId = useAuthStore.getState().user?.id;
      set({
        activeLobby: updated,
        flipped: Boolean(userId && updated.player_black_id === userId),
        busy: false,
      });
      playTactileSound('click', useThemeStore.getState().soundEnabled);
    } catch (err) {
      const msg = err instanceof ApiError ? err.detail : 'Не удалось выбрать сторону';
      set({ busy: false, error: msg });
    }
  },

  toggleReady: async (ready) => {
    const lobby = get().activeLobby;
    if (!lobby) return;
    set({ busy: true, error: null });
    try {
      const updated = await setReady(lobby.id, ready);
      set({ activeLobby: updated, busy: false });
      playTactileSound(updated.status === 'active' ? 'start' : 'click', useThemeStore.getState().soundEnabled);
    } catch (err) {
      const msg = err instanceof ApiError ? err.detail : 'Не удалось обновить готовность';
      set({ busy: false, error: msg });
    }
  },

  leaveCurrentLobby: async () => {
    const lobby = get().activeLobby;
    if (!lobby) return;
    set({ busy: true, error: null });
    try {
      await leaveLobby(lobby.id);
      stopSse();
      saveActiveLobbyId(null);
      set({
        activeLobby: null,
        serverMoves: [],
        disconnectTimers: [],
        sseStatus: 'disconnected',
        busy: false,
      });
      await get().refreshLobbies();
    } catch (err) {
      const msg = err instanceof ApiError ? err.detail : 'Не удалось покинуть лобби';
      set({ busy: false, error: msg });
    }
  },

  resignCurrentLobby: async () => {
    const lobby = get().activeLobby;
    if (!lobby) return;
    set({ busy: true, error: null });
    try {
      const updated = await resignLobby(lobby.id);
      saveActiveLobbyId(null);
      set({ activeLobby: updated, disconnectTimers: [], busy: false });
      playTactileSound('check', useThemeStore.getState().soundEnabled);
    } catch (err) {
      const msg = err instanceof ApiError ? err.detail : 'Не удалось сдаться';
      set({ busy: false, error: msg });
    }
  },

  submitOnlineMove: async (from, to, promotion = null) => {
    const lobby = get().activeLobby;
    if (!lobby || lobby.status !== 'active') return false;

    set({ error: null });
    try {
      const res = await makeMove(lobby.id, {
        from_square: from,
        to_square: to,
        promotion_piece: promotion,
      });

      set((state) => {
        const exists = state.serverMoves.some((m) => m.id === res.id);
        const nextMoves = exists ? state.serverMoves : [...state.serverMoves, res];
        if (res.lobby_status === 'finished') {
          saveActiveLobbyId(null);
        }
        const nextLobby = state.activeLobby
          ? {
              ...state.activeLobby,
              fen: res.fen_after,
              turn: res.turn,
              status: res.lobby_status,
              result: res.result,
              winner_side: res.winner_side,
              winner_id: res.winner_id,
              winner_login: res.winner_login,
            }
          : null;
        return { activeLobby: nextLobby, serverMoves: nextMoves };
      });
      return true;
    } catch (err) {
      const msg = err instanceof ApiError ? err.detail : 'Недопустимый ход';
      set({ error: msg });
      return false;
    }
  },

  makeSandboxMove: (from, to, promotion = null) => {
    const state = get();
    const chess = new Chess(state.sandboxFen);
    let moveResult;
    try {
      moveResult = chess.move({
        from,
        to,
        promotion: promotion ? promotionToChessJs(promotion) : 'q',
      });
    } catch {
      return false;
    }

    if (!moveResult) return false;

    const soundOn = useThemeStore.getState().soundEnabled;
    if (chess.inCheck()) playTactileSound('check', soundOn);
    else if (moveResult.captured) playTactileSound('capture', soundOn);
    else playTactileSound('move', soundOn);

    const nextFen = chess.fen();
    set({
      sandboxFen: nextFen,
      sandboxHistory: [...state.sandboxHistory, moveResult.san],
      sandboxFens: [...state.sandboxFens, nextFen],
      sandboxLastMove: [from, to],
    });

    if (get().sandboxVsBot && !chess.isGameOver() && chess.turn() === 'b') {
      if (botTimer) window.clearTimeout(botTimer);
      set({ sandboxBotThinking: true });
      botTimer = window.setTimeout(() => {
        const current = get();
        if (!current.sandboxVsBot || current.mode !== 'sandbox') {
          set({ sandboxBotThinking: false });
          return;
        }
        const botChess = new Chess(current.sandboxFen);
        const botMove = pickSimpleBotMove(botChess);
        if (botMove) {
          const applied = botChess.move(botMove);
          if (applied) {
            const sfx = useThemeStore.getState().soundEnabled;
            if (botChess.inCheck()) playTactileSound('check', sfx);
            else if (applied.captured) playTactileSound('capture', sfx);
            else playTactileSound('move', sfx);

            const fenAfter = botChess.fen();
            set({
              sandboxFen: fenAfter,
              sandboxHistory: [...current.sandboxHistory, applied.san],
              sandboxFens: [...current.sandboxFens, fenAfter],
              sandboxLastMove: [applied.from as Key, applied.to as Key],
              sandboxBotThinking: false,
            });
            return;
          }
        }
        set({ sandboxBotThinking: false });
      }, 320);
    }

    return true;
  },

  undoSandbox: () => {
    if (botTimer) {
      window.clearTimeout(botTimer);
      botTimer = null;
    }
    const { sandboxFens, sandboxHistory, sandboxVsBot } = get();
    if (sandboxFens.length <= 1) return;

    const chess = new Chess(sandboxFens[sandboxFens.length - 1]);
    const steps = sandboxVsBot && chess.turn() === 'w' && sandboxFens.length >= 3 ? 2 : 1;
    const nextFens = sandboxFens.slice(0, Math.max(1, sandboxFens.length - steps));
    const nextHistory = sandboxHistory.slice(0, Math.max(0, sandboxHistory.length - steps));

    playTactileSound('click', useThemeStore.getState().soundEnabled);
    set({
      sandboxFen: nextFens[nextFens.length - 1],
      sandboxFens: nextFens,
      sandboxHistory: nextHistory,
      sandboxLastMove: null,
      sandboxBotThinking: false,
    });
  },

  resetSandbox: () => {
    if (botTimer) {
      window.clearTimeout(botTimer);
      botTimer = null;
    }
    playTactileSound('click', useThemeStore.getState().soundEnabled);
    set({
      sandboxFen: STARTING_FEN,
      sandboxHistory: [],
      sandboxFens: [STARTING_FEN],
      sandboxLastMove: null,
      sandboxBotThinking: false,
    });
  },

  toggleSandboxBot: () => {
    playTactileSound('click', useThemeStore.getState().soundEnabled);
    set((s) => ({ sandboxVsBot: !s.sandboxVsBot }));
  },
}));
