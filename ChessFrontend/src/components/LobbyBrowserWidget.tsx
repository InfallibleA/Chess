import { useEffect, useState } from 'react';
import { AlertCircle, Plus, RefreshCw, Users, X } from 'lucide-react';
import { playTactileSound } from '../lib/sound';
import { useGameStore } from '../store/useGameStore';
import { useThemeStore } from '../store/useThemeStore';

export function LobbyBrowserWidget() {
  const {
    waitingLobbies,
    myLobbies,
    lobbyNotice,
    busy,
    error,
    refreshLobbies,
    createAndOpenLobby,
    openLobby,
    clearLobbyNotice,
  } = useGameStore();
  const { soundEnabled } = useThemeStore();
  const [joinId, setJoinId] = useState('');

  useEffect(() => {
    void refreshLobbies();
  }, [refreshLobbies]);

  const handleJoinById = () => {
    const trimmed = joinId.trim();
    if (!trimmed) return;
    playTactileSound('click', soundEnabled);
    void openLobby(trimmed, true);
  };

  return (
    <div className="space-y-3">
      {/* Create & Quick Join Widget */}
      <div className="lucent-widget p-4 space-y-3">
        <div className="flex items-center justify-between gap-2">
          <div>
            <span className="text-xs font-mono-tabular uppercase text-[var(--ink-muted)]">
              LOBBIES // MULTIPLAYER
            </span>
            <h2 className="font-dot text-lg font-bold tracking-wider uppercase">MATCHMAKING</h2>
          </div>
          <div className="flex items-center gap-1.5">
            <button
              type="button"
              disabled={busy}
              onClick={() => {
                playTactileSound('click', soundEnabled);
                void refreshLobbies();
              }}
              className="ui-pill px-2.5 py-1.5 text-xs font-mono-tabular"
              title="Обновить список лобби"
            >
              <RefreshCw className={`w-3.5 h-3.5 ${busy ? 'animate-spin' : ''}`} />
            </button>
            <button
              type="button"
              disabled={busy}
              onClick={() => {
                playTactileSound('click', soundEnabled);
                void createAndOpenLobby();
              }}
              className="ui-pill is-active px-3.5 py-1.5 text-xs font-mono-tabular uppercase"
            >
              <Plus className="w-3.5 h-3.5" />
              NEW LOBBY
            </button>
          </div>
        </div>

        {/* Join by UUID */}
        <div className="flex gap-2">
          <input
            type="text"
            value={joinId}
            onChange={(e) => setJoinId(e.target.value)}
            placeholder="Вставьте UUID лобби для входа..."
            className="ui-input font-mono-tabular text-xs"
          />
          <button
            type="button"
            disabled={!joinId.trim() || busy}
            onClick={handleJoinById}
            className="ui-pill px-3.5 py-2 text-xs font-mono-tabular uppercase shrink-0"
          >
            JOIN
          </button>
        </div>

        {lobbyNotice && (
          <div className="rounded-xl border border-[#D71921]/70 bg-[#D71921]/12 px-3 py-2.5 flex items-start justify-between gap-2 text-xs">
            <div className="flex items-start gap-2">
              <AlertCircle className="w-4 h-4 text-[#D71921] shrink-0 mt-0.5" />
              <span>{lobbyNotice}</span>
            </div>
            <button
              type="button"
              onClick={clearLobbyNotice}
              className="text-[var(--ink-muted)] hover:text-[var(--ink-primary)] cursor-pointer shrink-0"
              aria-label="Закрыть уведомление"
            >
              <X className="w-3.5 h-3.5" />
            </button>
          </div>
        )}

        {error && (
          <div className="rounded-xl border border-[#D71921] bg-[#D71921]/15 px-3 py-2 text-xs">
            {error}
          </div>
        )}
      </div>

      {/* Waiting Lobbies List */}
      <div className="lucent-widget p-4 space-y-2.5">
        <div className="flex items-center justify-between">
          <span className="text-xs font-mono-tabular uppercase text-[var(--ink-muted)]">
            OPEN LOBBIES ({waitingLobbies.length})
          </span>
          <Users className="w-3.5 h-3.5 text-[var(--ink-muted)]" />
        </div>

        <div className="thin-scroll max-h-52 overflow-y-auto space-y-1.5">
          {waitingLobbies.length === 0 ? (
            <div className="rounded-xl border border-[var(--glass-border)] bg-[var(--glass-surface-strong)] px-3 py-3 text-xs text-[var(--ink-muted)] font-mono-tabular">
              Нет открытых лобби. Создайте новое кнопкой NEW LOBBY.
            </div>
          ) : (
            waitingLobbies.map((lobby) => (
              <div
                key={lobby.id}
                className="flex items-center justify-between gap-2 rounded-xl border border-[var(--glass-border)] bg-[var(--glass-surface-strong)] px-3 py-2.5"
              >
                <div className="min-w-0">
                  <div className="text-xs font-mono-tabular font-medium truncate">
                    @{lobby.creator_login ?? lobby.id.slice(0, 8)}
                  </div>
                  <div className="text-[11px] font-mono-tabular text-[var(--ink-muted)] truncate">
                    W: {lobby.player_white_login ?? '—'} · B: {lobby.player_black_login ?? '—'}
                  </div>
                </div>
                <button
                  type="button"
                  disabled={busy}
                  onClick={() => {
                    playTactileSound('click', soundEnabled);
                    void openLobby(lobby.id, true);
                  }}
                  className="ui-pill is-active px-3 py-1 text-xs font-mono-tabular uppercase shrink-0"
                >
                  JOIN
                </button>
              </div>
            ))
          )}
        </div>
      </div>

      {/* My Lobbies */}
      {myLobbies.length > 0 && (
        <div className="lucent-widget p-4 space-y-2.5">
          <span className="text-xs font-mono-tabular uppercase text-[var(--ink-muted)]">
            MY GAMES ({myLobbies.length})
          </span>
          <div className="thin-scroll max-h-44 overflow-y-auto space-y-1.5">
            {myLobbies.map((lobby) => (
              <div
                key={lobby.id}
                className="flex items-center justify-between gap-2 rounded-xl border border-[var(--glass-border)] bg-[var(--glass-surface-strong)] px-3 py-2"
              >
                <div className="min-w-0">
                  <div className="flex items-center gap-2">
                    <span
                      className={`w-1.5 h-1.5 rounded-full ${
                        lobby.status === 'active'
                          ? 'bg-[#D71921]'
                          : lobby.status === 'waiting'
                            ? 'bg-[var(--ink-primary)]'
                            : 'bg-[var(--ink-muted)]'
                      }`}
                    />
                    <span className="text-xs font-mono-tabular uppercase">{lobby.status}</span>
                    {lobby.result && (
                      <span className="text-xs font-dot font-bold text-[#D71921]">{lobby.result}</span>
                    )}
                  </div>
                  <div className="text-[11px] font-mono-tabular text-[var(--ink-muted)] truncate">
                    {lobby.player_white_login ?? 'OPEN'} vs {lobby.player_black_login ?? 'OPEN'}
                  </div>
                </div>
                <button
                  type="button"
                  disabled={busy}
                  onClick={() => {
                    playTactileSound('click', soundEnabled);
                    void openLobby(lobby.id, false);
                  }}
                  className="ui-pill px-3 py-1 text-xs font-mono-tabular uppercase shrink-0"
                >
                  OPEN
                </button>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
