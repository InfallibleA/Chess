import { Chess } from 'chess.js';
import { Bot, RotateCcw, RotateCw, Undo2, Users } from 'lucide-react';
import { getCapturedFromFen } from '../lib/chess-helpers';
import { playTactileSound } from '../lib/sound';
import { useGameStore } from '../store/useGameStore';
import { useThemeStore } from '../store/useThemeStore';

export function SandboxWidgets() {
  const {
    sandboxFen,
    sandboxHistory,
    sandboxVsBot,
    sandboxBotThinking,
    toggleSandboxBot,
    undoSandbox,
    resetSandbox,
    toggleFlip,
  } = useGameStore();
  const { seedHex, adaptiveTint, soundEnabled } = useThemeStore();

  const chess = new Chess(sandboxFen);
  const isCheck = chess.inCheck();
  const isMate = chess.isCheckmate();
  const isDraw = chess.isDraw();
  const { whiteCaptured, blackCaptured } = getCapturedFromFen(sandboxFen);

  const banner = isMate
    ? 'CHECKMATE!'
    : isDraw
      ? 'DRAW'
      : isCheck
        ? 'CHECK!'
        : sandboxBotThinking
          ? 'BOT THINKING'
          : chess.turn() === 'w'
            ? 'WHITE TURN'
            : 'BLACK TURN';

  const danger = isCheck || isMate;

  return (
    <div className="space-y-3">
      {/* Telemetry Banner Widget */}
      <div className="lucent-widget p-4 space-y-3">
        <div className="flex items-center justify-between">
          <span className="text-xs font-mono-tabular uppercase text-[var(--ink-muted)]">
            SANDBOX // OFFLINE PRACTICE
          </span>
          <span className="inline-flex items-center gap-1.5 text-xs font-mono-tabular text-[var(--ink-secondary)]">
            <span
              className="w-2.5 h-2.5 rounded-full border border-[var(--glass-border)]"
              style={{ background: adaptiveTint ? seedHex : 'var(--ink-primary)' }}
            />
            {adaptiveTint ? seedHex : 'MONO'}
          </span>
        </div>

        <div className="rounded-2xl border border-[var(--glass-border)] bg-[var(--glass-surface-strong)] px-3.5 py-3 flex items-center justify-between gap-3">
          <span
            className={`font-dot text-lg sm:text-xl font-bold tracking-widest uppercase ${
              danger ? 'text-[#D71921]' : ''
            }`}
          >
            {banner}
          </span>
          <span className="text-xs font-mono-tabular text-[var(--ink-muted)] shrink-0">
            PLY {String(sandboxHistory.length).padStart(3, '0')}
          </span>
        </div>

        <div className="grid grid-cols-2 gap-2">
          <div className="rounded-xl border border-[var(--glass-border)] bg-[var(--glass-surface-strong)] p-2.5 space-y-1">
            <span className="text-[11px] font-mono-tabular uppercase text-[var(--ink-muted)]">
              WHITE CAPTURED
            </span>
            <div className="flex flex-wrap gap-0.5 min-h-[18px]">
              {whiteCaptured.length ? (
                whiteCaptured.map((code, i) => (
                  <img key={`${code}-${i}`} src={`/pieces/classic/${code}.svg`} alt={code} className="w-4 h-4" />
                ))
              ) : (
                <span className="text-xs font-mono-tabular text-[var(--ink-muted)]">—</span>
              )}
            </div>
          </div>

          <div className="rounded-xl border border-[var(--glass-border)] bg-[var(--glass-surface-strong)] p-2.5 space-y-1">
            <span className="text-[11px] font-mono-tabular uppercase text-[var(--ink-muted)]">
              BLACK CAPTURED
            </span>
            <div className="flex flex-wrap gap-0.5 min-h-[18px]">
              {blackCaptured.length ? (
                blackCaptured.map((code, i) => (
                  <img key={`${code}-${i}`} src={`/pieces/classic/${code}.svg`} alt={code} className="w-4 h-4" />
                ))
              ) : (
                <span className="text-xs font-mono-tabular text-[var(--ink-muted)]">—</span>
              )}
            </div>
          </div>
        </div>
      </div>

      {/* Move History + Controls Widget */}
      <div className="lucent-widget p-4 space-y-3">
        <div className="flex items-center justify-between">
          <span className="text-xs font-mono-tabular uppercase text-[var(--ink-muted)]">
            NOTATION // SAN
          </span>
          <button
            type="button"
            onClick={toggleSandboxBot}
            className={`ui-pill px-3 py-1 text-xs font-mono-tabular uppercase ${
              sandboxVsBot ? 'is-active' : ''
            }`}
          >
            {sandboxVsBot ? <Bot className="w-3.5 h-3.5" /> : <Users className="w-3.5 h-3.5" />}
            {sandboxVsBot ? 'VS BOT' : '2P LOCAL'}
          </button>
        </div>

        <div className="thin-scroll h-48 overflow-y-auto rounded-xl border border-[var(--glass-border)] bg-[var(--glass-surface-strong)] p-2 space-y-1 text-xs font-mono-tabular">
          {sandboxHistory.length === 0 ? (
            <div className="px-2 py-1 text-[var(--ink-muted)]">
              Перетащите фигуру на монохромной доске или кликните по клеткам.
            </div>
          ) : (
            Array.from({ length: Math.ceil(sandboxHistory.length / 2) }).map((_, rowIdx) => {
              const wMove = sandboxHistory[rowIdx * 2] ?? '';
              const bMove = sandboxHistory[rowIdx * 2 + 1] ?? '';
              const isLatest = rowIdx * 2 + 2 >= sandboxHistory.length;
              return (
                <div
                  key={rowIdx}
                  className={`grid grid-cols-12 items-center px-2 py-1 rounded-lg ${
                    isLatest ? 'bg-[var(--glass-elevated)]' : ''
                  }`}
                >
                  <span className="col-span-2 text-[var(--ink-muted)]">
                    {String(rowIdx + 1).padStart(2, '0')}.
                  </span>
                  <span
                    className={`col-span-5 ${
                      wMove.includes('+') || wMove.includes('#') ? 'text-[#D71921] font-semibold' : ''
                    }`}
                  >
                    {wMove}
                  </span>
                  <span
                    className={`col-span-5 ${
                      bMove.includes('+') || bMove.includes('#') ? 'text-[#D71921] font-semibold' : ''
                    }`}
                  >
                    {bMove}
                  </span>
                </div>
              );
            })
          )}
        </div>

        <div className="flex flex-wrap items-center gap-1.5">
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
          <button
            type="button"
            onClick={undoSandbox}
            disabled={sandboxHistory.length === 0}
            className="ui-pill px-3 py-1.5 text-xs font-mono-tabular uppercase"
          >
            <Undo2 className="w-3.5 h-3.5" />
            UNDO
          </button>
          <button
            type="button"
            onClick={resetSandbox}
            className="ui-pill px-3 py-1.5 text-xs font-mono-tabular uppercase"
          >
            <RotateCcw className="w-3.5 h-3.5" />
            RESET
          </button>
        </div>
      </div>
    </div>
  );
}
