import { useEffect, useState } from 'react';
import { Chess } from 'chess.js';
import { AlertTriangle, ArrowLeft, Check, Copy, Flag, RotateCw } from 'lucide-react';
import { formatServerMove, getCapturedFromFen, getPlayerSide } from '../lib/chess-helpers';
import { playTactileSound } from '../lib/sound';
import { useAuthStore } from '../store/useAuthStore';
import { useGameStore } from '../store/useGameStore';
import { useThemeStore } from '../store/useThemeStore';

export function LobbyRoomWidgets() {
  const {
    activeLobby,
    serverMoves,
    disconnectTimers,
    sseStatus,
    busy,
    error,
    closeActiveLobby,
    pickSide,
    toggleReady,
    leaveCurrentLobby,
    resignCurrentLobby,
    toggleFlip,
  } = useGameStore();
  const { user } = useAuthStore();
  const { seedHex, adaptiveTint, soundEnabled } = useThemeStore();

  const [copied, setCopied] = useState(false);
  const [confirmResign, setConfirmResign] = useState(false);
  const [nowMs, setNowMs] = useState(() => Date.now());

  const activeDisconnect = disconnectTimers.find((t) => t.user_id !== user?.id) ?? disconnectTimers[0] ?? null;

  useEffect(() => {
    if (!activeDisconnect) return;
    setNowMs(Date.now());
    const id = window.setInterval(() => setNowMs(Date.now()), 250);
    return () => window.clearInterval(id);
  }, [activeDisconnect]);

  if (!activeLobby) return null;

  const mySide = getPlayerSide(user?.id, activeLobby.player_white_id, activeLobby.player_black_id);
  const myReady =
    mySide === 'white' ? activeLobby.white_ready : mySide === 'black' ? activeLobby.black_ready : false;

  const chess = new Chess(activeLobby.fen);
  const isCheck = chess.inCheck();
  const { whiteCaptured, blackCaptured } = getCapturedFromFen(activeLobby.fen);

  let glyphStatus = activeLobby.status === 'waiting'
    ? 'WAITING ROOM'
    : activeLobby.status === 'finished'
      ? `RESULT ${activeLobby.result ?? 'END'}`
      : isCheck
        ? 'CHECK!'
        : activeLobby.turn === 'white'
          ? 'WHITE TURN'
          : 'BLACK TURN';

  const remainingDisconnectSec = activeDisconnect
    ? Math.max(0, Math.ceil((Date.parse(activeDisconnect.deadline_at) - nowMs) / 1000))
    : null;

  const statusIsDanger = isCheck || activeLobby.status === 'finished' || activeDisconnect !== null;

  const handleCopyId = async () => {
    try {
      await navigator.clipboard.writeText(activeLobby.id);
      playTactileSound('click', soundEnabled);
      setCopied(true);
      setTimeout(() => setCopied(false), 1500);
    } catch {
      // Ignore clipboard failure
    }
  };

  return (
    <div className="space-y-3">
      {/* Telemetry & Lobby ID Widget */}
      <div className="lucent-widget p-4 space-y-3">
        <div className="flex items-center justify-between gap-2">
          <button
            type="button"
            onClick={() => {
              playTactileSound('click', soundEnabled);
              closeActiveLobby();
            }}
            className="ui-pill px-2.5 py-1 text-xs font-mono-tabular uppercase"
          >
            <ArrowLeft className="w-3.5 h-3.5" />
            LOBBIES
          </button>

          <div className="flex items-center gap-2 text-xs font-mono-tabular">
            <span
              className={
                sseStatus === 'connected'
                  ? 'led-red led-pulse'
                  : 'w-2 h-2 rounded-full bg-[var(--ink-muted)]'
              }
            />
            <span className="uppercase text-[var(--ink-secondary)]">SSE: {sseStatus}</span>
            <button
              type="button"
              onClick={() => void handleCopyId()}
              className="ui-pill px-2.5 py-1 text-xs font-mono-tabular"
              title="Скопировать UUID лобби для приглашения"
            >
              {copied ? <Check className="w-3 h-3 text-[#D71921]" /> : <Copy className="w-3 h-3" />}
              {copied ? 'COPIED' : activeLobby.id.slice(0, 8)}
            </button>
          </div>
        </div>

        <div className="rounded-2xl border border-[var(--glass-border)] bg-[var(--glass-surface-strong)] px-3.5 py-3 flex items-center justify-between gap-3">
          <span
            className={`font-dot text-lg sm:text-xl font-bold tracking-widest uppercase ${
              statusIsDanger ? 'text-[#D71921]' : ''
            }`}
          >
            {glyphStatus}
          </span>
          <span className="inline-flex items-center gap-1.5 text-xs font-mono-tabular text-[var(--ink-muted)] shrink-0">
            <span
              className="w-2.5 h-2.5 rounded-full border border-[var(--glass-border)]"
              style={{ background: adaptiveTint ? seedHex : 'var(--ink-primary)' }}
            />
            PLY {String(serverMoves.length).padStart(3, '0')}
          </span>
        </div>

        {activeDisconnect && remainingDisconnectSec !== null && activeLobby.status === 'active' && (
          <div className="rounded-xl border border-[#D71921] bg-[#D71921]/15 px-3 py-2.5 space-y-1.5">
            <div className="flex items-center justify-between gap-2 text-xs font-mono-tabular">
              <span className="inline-flex items-center gap-1.5 text-[#D71921] uppercase font-semibold">
                <AlertTriangle className="w-3.5 h-3.5 shrink-0" />
                @{activeDisconnect.login} ОТКЛЮЧИЛСЯ
              </span>
              <span className="font-dot text-sm font-bold text-[#D71921]">
                {String(remainingDisconnectSec).padStart(2, '0')}S
              </span>
            </div>
            <div className="text-[11px] text-[var(--ink-secondary)]">
              Если игрок не вернётся за {activeDisconnect.timeout_seconds} сек., партия завершится и лобби закроется.
            </div>
          </div>
        )}

        {error && (
          <div className="rounded-xl border border-[#D71921] bg-[#D71921]/15 px-3 py-2 text-xs">
            {error}
          </div>
        )}
      </div>

      {/* Seats, Sides & Ready Control Widget */}
      <div className="lucent-widget p-4 space-y-3">
        <div className="grid grid-cols-2 gap-2">
          {/* White Seat */}
          <div
            className={`rounded-2xl border p-3 space-y-1.5 ${
              activeLobby.status === 'active' && activeLobby.turn === 'white'
                ? 'border-[var(--ink-primary)] bg-[var(--glass-elevated)]'
                : 'border-[var(--glass-border)] bg-[var(--glass-surface-strong)]'
            }`}
          >
            <div className="flex items-center justify-between">
              <span className="text-[11px] font-mono-tabular uppercase text-[var(--ink-muted)]">WHITE</span>
              {activeLobby.status === 'waiting' && activeLobby.white_ready && (
                <span className="text-[10px] font-mono-tabular uppercase text-[#D71921]">READY</span>
              )}
            </div>
            <div className="text-sm font-medium truncate">
              {activeLobby.player_white_login ?? 'OPEN SEAT'}
            </div>
            <div className="flex flex-wrap gap-0.5 min-h-[18px]">
              {whiteCaptured.map((code, idx) => (
                <img key={`${code}-${idx}`} src={`/pieces/classic/${code}.svg`} alt={code} className="w-4 h-4" />
              ))}
            </div>
          </div>

          {/* Black Seat */}
          <div
            className={`rounded-2xl border p-3 space-y-1.5 ${
              activeLobby.status === 'active' && activeLobby.turn === 'black'
                ? 'border-[var(--ink-primary)] bg-[var(--glass-elevated)]'
                : 'border-[var(--glass-border)] bg-[var(--glass-surface-strong)]'
            }`}
          >
            <div className="flex items-center justify-between">
              <span className="text-[11px] font-mono-tabular uppercase text-[var(--ink-muted)]">BLACK</span>
              {activeLobby.status === 'waiting' && activeLobby.black_ready && (
                <span className="text-[10px] font-mono-tabular uppercase text-[#D71921]">READY</span>
              )}
            </div>
            <div className="text-sm font-medium truncate">
              {activeLobby.player_black_login ?? 'OPEN SEAT'}
            </div>
            <div className="flex flex-wrap gap-0.5 min-h-[18px]">
              {blackCaptured.map((code, idx) => (
                <img key={`${code}-${idx}`} src={`/pieces/classic/${code}.svg`} alt={code} className="w-4 h-4" />
              ))}
            </div>
          </div>
        </div>

        {/* Waiting Room Controls */}
        {activeLobby.status === 'waiting' && (
          <div className="space-y-2.5 pt-1">
            {activeLobby.waiting_players.length > 0 && (
              <div className="text-xs font-mono-tabular text-[var(--ink-secondary)]">
                WAITING:{' '}
                {activeLobby.waiting_players.map((p) => `@${p.login}`).join(', ')}
              </div>
            )}

            <div className="grid grid-cols-3 gap-1.5">
              <button
                type="button"
                disabled={busy}
                onClick={() => void pickSide('white')}
                className={`ui-pill py-1.5 text-xs font-mono-tabular uppercase ${
                  mySide === 'white' ? 'is-active' : ''
                }`}
              >
                PLAY WHITE
              </button>
              <button
                type="button"
                disabled={busy}
                onClick={() => void pickSide(null)}
                className={`ui-pill py-1.5 text-xs font-mono-tabular uppercase ${
                  mySide === null ? 'is-active' : ''
                }`}
              >
                SPECTATE
              </button>
              <button
                type="button"
                disabled={busy}
                onClick={() => void pickSide('black')}
                className={`ui-pill py-1.5 text-xs font-mono-tabular uppercase ${
                  mySide === 'black' ? 'is-active' : ''
                }`}
              >
                PLAY BLACK
              </button>
            </div>

            {mySide && (
              <button
                type="button"
                disabled={busy}
                onClick={() => void toggleReady(!myReady)}
                className={`ui-pill w-full py-2 text-xs font-mono-tabular uppercase tracking-wider ${
                  myReady ? 'is-danger' : 'is-active'
                }`}
              >
                {myReady ? 'CANCEL READY' : 'CONFIRM READY'}
              </button>
            )}
          </div>
        )}
      </div>

      {/* Move History Widget */}
      <div className="lucent-widget p-4 space-y-2.5">
        <div className="flex items-center justify-between">
          <span className="text-xs font-mono-tabular uppercase text-[var(--ink-muted)]">
            MOVES // HISTORY
          </span>
          <span className="text-xs font-mono-tabular text-[var(--ink-secondary)]">
            {activeLobby.winner_login ? `WINNER: @${activeLobby.winner_login}` : activeLobby.status.toUpperCase()}
          </span>
        </div>

        <div className="thin-scroll h-44 overflow-y-auto rounded-xl border border-[var(--glass-border)] bg-[var(--glass-surface-strong)] p-2 space-y-1 text-xs font-mono-tabular">
          {serverMoves.length === 0 ? (
            <div className="px-2 py-1 text-[var(--ink-muted)]">
              {activeLobby.status === 'waiting'
                ? 'Выберите стороны и нажмите READY, чтобы начать партию.'
                : 'Партия началась — ожидается первый ход белых.'}
            </div>
          ) : (
            Array.from({ length: Math.ceil(serverMoves.length / 2) }).map((_, rowIdx) => {
              const wMove = serverMoves[rowIdx * 2];
              const bMove = serverMoves[rowIdx * 2 + 1];
              const wText = wMove ? formatServerMove(wMove) : '';
              const bText = bMove ? formatServerMove(bMove) : '';
              const isLatest = rowIdx * 2 + 2 >= serverMoves.length;
              return (
                <div
                  key={wMove?.id ?? rowIdx}
                  className={`grid grid-cols-12 items-center px-2 py-1 rounded-lg ${
                    isLatest ? 'bg-[var(--glass-elevated)]' : ''
                  }`}
                >
                  <span className="col-span-2 text-[var(--ink-muted)]">
                    {String(rowIdx + 1).padStart(2, '0')}.
                  </span>
                  <span
                    className={`col-span-5 ${
                      wMove?.is_check || wMove?.is_checkmate ? 'text-[#D71921] font-semibold' : ''
                    }`}
                  >
                    {wText}
                  </span>
                  <span
                    className={`col-span-5 ${
                      bMove?.is_check || bMove?.is_checkmate ? 'text-[#D71921] font-semibold' : ''
                    }`}
                  >
                    {bText}
                  </span>
                </div>
              );
            })
          )}
        </div>

        {/* Bottom Actions */}
        <div className="flex flex-wrap items-center justify-between gap-2 pt-1">
          <button
            type="button"
            onClick={() => {
              playTactileSound('click', soundEnabled);
              toggleFlip();
            }}
            className="ui-pill px-3 py-1.5 text-xs font-mono-tabular uppercase"
          >
            <RotateCw className="w-3.5 h-3.5" />
            FLIP
          </button>

          <div className="flex items-center gap-1.5">
            {activeLobby.status === 'waiting' && (
              <button
                type="button"
                disabled={busy}
                onClick={() => void leaveCurrentLobby()}
                className="ui-pill px-3 py-1.5 text-xs font-mono-tabular uppercase"
              >
                LEAVE
              </button>
            )}

            {activeLobby.status === 'active' && mySide && (
              <button
                type="button"
                disabled={busy}
                onClick={() => {
                  if (!confirmResign) {
                    setConfirmResign(true);
                    setTimeout(() => setConfirmResign(false), 3000);
                    return;
                  }
                  setConfirmResign(false);
                  void resignCurrentLobby();
                }}
                className={`ui-pill px-3 py-1.5 text-xs font-mono-tabular uppercase ${
                  confirmResign ? 'is-danger' : ''
                }`}
              >
                <Flag className="w-3.5 h-3.5" />
                {confirmResign ? 'CONFIRM RESIGN?' : 'RESIGN'}
              </button>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
