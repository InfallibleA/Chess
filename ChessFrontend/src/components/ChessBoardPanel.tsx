import { useEffect, useMemo, useRef, useState } from 'react';
import { Chess } from 'chess.js';
import { Chessground } from '@lichess-org/chessground';
import type { Api as ChessgroundApi } from '@lichess-org/chessground/api';
import type { Color, Key } from '@lichess-org/chessground/types';
import { getTurnColor, isPromotionMove, toDests } from '../lib/chess-helpers';
import type { ChessColor, PromotionPiece } from '../types/api';

interface ChessBoardPanelProps {
  fen: string;
  orientation: ChessColor;
  movableColor: Color | 'both' | undefined;
  lastMove?: [Key, Key] | null;
  disabled?: boolean;
  onMove: (from: Key, to: Key, promotion?: PromotionPiece | null) => Promise<boolean> | boolean;
}

const PROMOTION_OPTIONS: { piece: PromotionPiece; code: string; label: string }[] = [
  { piece: 'queen', code: 'Q', label: 'QUEEN' },
  { piece: 'rook', code: 'R', label: 'ROOK' },
  { piece: 'bishop', code: 'B', label: 'BISHOP' },
  { piece: 'knight', code: 'N', label: 'KNIGHT' },
];

export function ChessBoardPanel({
  fen,
  orientation,
  movableColor,
  lastMove,
  disabled = false,
  onMove,
}: ChessBoardPanelProps) {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const cgRef = useRef<ChessgroundApi | null>(null);
  const onMoveRef = useRef(onMove);
  onMoveRef.current = onMove;

  const [pendingPromotion, setPendingPromotion] = useState<{
    from: Key;
    to: Key;
    color: 'w' | 'b';
  } | null>(null);

  const chess = useMemo(() => {
    try {
      return new Chess(fen);
    } catch {
      return new Chess();
    }
  }, [fen]);

  const turnColor = getTurnColor(chess);
  const dests = useMemo(() => (disabled ? new Map() : toDests(chess)), [chess, disabled]);
  const isCheck = chess.inCheck();

  // Mount Chessground once
  useEffect(() => {
    if (!containerRef.current) return;
    const api = Chessground(containerRef.current, {
      fen,
      orientation,
      coordinates: true,
      animation: {
        enabled: true,
        duration: 180,
      },
      highlight: {
        lastMove: true,
        check: true,
      },
      movable: {
        free: false,
        showDests: true,
        events: {
          after: (orig, dest) => {
            const currentChess = new Chess(cgRef.current?.getFen() ? fenRef.current : fen);
            if (isPromotionMove(currentChess, orig, dest)) {
              setPendingPromotion({
                from: orig,
                to: dest,
                color: currentChess.turn(),
              });
              return;
            }
            void Promise.resolve(onMoveRef.current(orig, dest, null)).then((ok) => {
              if (!ok && cgRef.current) {
                cgRef.current.set({ fen: fenRef.current });
              }
            });
          },
        },
      },
      drawable: {
        enabled: true,
      },
    });
    cgRef.current = api;

    return () => {
      api.destroy();
      cgRef.current = null;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const fenRef = useRef(fen);
  fenRef.current = fen;

  // Sync props into Chessground
  useEffect(() => {
    const api = cgRef.current;
    if (!api) return;

    api.set({
      fen,
      orientation,
      turnColor,
      check: isCheck,
      lastMove: lastMove ?? undefined,
      movable: {
        free: false,
        color: disabled ? undefined : movableColor,
        dests,
      },
    });
  }, [fen, orientation, turnColor, isCheck, lastMove, disabled, movableColor, dests]);

  const handleChoosePromotion = async (piece: PromotionPiece) => {
    if (!pendingPromotion) return;
    const { from, to } = pendingPromotion;
    setPendingPromotion(null);
    const ok = await Promise.resolve(onMoveRef.current(from, to, piece));
    if (!ok && cgRef.current) {
      cgRef.current.set({ fen: fenRef.current });
    }
  };

  const handleCancelPromotion = () => {
    setPendingPromotion(null);
    cgRef.current?.set({ fen: fenRef.current });
  };

  return (
    <div className="monochrome-board-shell relative">
      <div className="cg-monochrome-wrap">
        <div ref={containerRef} className="w-full h-full" />
      </div>

      {/* Bauhaus Pawn Promotion Overlay */}
      {pendingPromotion && (
        <div className="absolute inset-0 z-20 flex items-center justify-center bg-black/55 rounded-[18px] p-4">
          <div className="lucent-widget p-4 w-full max-w-xs space-y-3">
            <div className="flex items-center justify-between">
              <span className="font-dot text-sm font-bold uppercase tracking-wider">PROMOTE PAWN</span>
              <button
                type="button"
                onClick={handleCancelPromotion}
                className="text-xs font-mono-tabular text-[var(--ink-muted)] hover:text-[var(--ink-primary)] cursor-pointer"
              >
                ESC
              </button>
            </div>
            <div className="grid grid-cols-4 gap-2">
              {PROMOTION_OPTIONS.map((opt) => (
                <button
                  key={opt.piece}
                  type="button"
                  onClick={() => void handleChoosePromotion(opt.piece)}
                  className="flex flex-col items-center gap-1.5 p-2 rounded-xl border border-[var(--glass-border)] bg-[var(--glass-surface-strong)] hover:border-[var(--ink-primary)] transition cursor-pointer"
                >
                  <img
                    src={`/pieces/classic/${pendingPromotion.color}${opt.code}.svg`}
                    alt={opt.label}
                    className="w-10 h-10"
                  />
                  <span className="text-[10px] font-mono-tabular uppercase text-[var(--ink-secondary)]">
                    {opt.code}
                  </span>
                </button>
              ))}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
