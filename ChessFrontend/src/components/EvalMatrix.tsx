import { useEffect, useMemo, useRef } from 'react';
import { Chess } from 'chess.js';
import { evaluateFen } from '../lib/chess-helpers';
import { useThemeStore } from '../store/useThemeStore';

interface EvalMatrixProps {
  fen: string;
}

export function EvalMatrix({ fen }: EvalMatrixProps) {
  const canvasRef = useRef<HTMLCanvasElement | null>(null);
  const { lightMode, adaptiveTint, seedHex } = useThemeStore();

  const { score, isCheck } = useMemo(() => {
    try {
      const c = new Chess(fen);
      return { score: evaluateFen(fen), isCheck: c.inCheck() };
    } catch {
      return { score: 0, isCheck: false };
    }
  }, [fen]);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;

    const dpr = window.devicePixelRatio || 1;
    const cssW = 24;
    const cssH = 340;
    canvas.width = cssW * dpr;
    canvas.height = cssH * dpr;
    canvas.style.width = `${cssW}px`;
    canvas.style.height = `${cssH}px`;

    const ctx = canvas.getContext('2d');
    if (!ctx) return;
    ctx.scale(dpr, dpr);
    ctx.clearRect(0, 0, cssW, cssH);

    const rootStyles = getComputedStyle(document.documentElement);
    const onColor = rootStyles.getPropertyValue('--dot-on').trim() || '#F5F5F7';
    const offColor = rootStyles.getPropertyValue('--dot-off').trim() || 'rgba(245,245,247,0.13)';

    const clamped = Math.max(-8, Math.min(8, score));
    const whiteRatio = 0.5 + clamped / 16;

    const cols = 3;
    const rows = 38;
    const dotR = 2.1;
    const stepX = cssW / cols;
    const stepY = cssH / rows;
    const whiteRows = Math.round(whiteRatio * rows);

    for (let r = 0; r < rows; r++) {
      const fromBottom = rows - 1 - r;
      const isWhiteRow = fromBottom < whiteRows;
      const isDivider = fromBottom === whiteRows;

      for (let c = 0; c < cols; c++) {
        ctx.beginPath();
        ctx.arc(c * stepX + stepX / 2, r * stepY + stepY / 2, dotR, 0, Math.PI * 2);
        ctx.fillStyle = isDivider && isCheck ? '#D71921' : isWhiteRow ? onColor : offColor;
        ctx.fill();
      }
    }
  }, [score, isCheck, lightMode, adaptiveTint, seedHex]);

  const formatted = `${score >= 0 ? '+' : ''}${score.toFixed(1)}`;

  return (
    <div className="lucent-widget hidden sm:flex flex-col items-center justify-between py-3 px-2 shrink-0 w-12">
      <span className="text-[11px] font-mono-tabular text-[var(--ink-secondary)]">{formatted}</span>
      <canvas ref={canvasRef} className="my-2" aria-label="Material evaluation matrix" />
      <span className="text-[10px] font-mono-tabular uppercase text-[var(--ink-muted)]">EV</span>
    </div>
  );
}
