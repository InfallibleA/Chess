import { Chess, type Square } from 'chess.js';
import type { Color, Dests, Key } from '@lichess-org/chessground/types';
import type { ChessColor, MoveResponse, PromotionPiece } from '../types/api';

const PIECE_VALUES: Record<string, number> = {
  p: 1,
  n: 3,
  b: 3.1,
  r: 5,
  q: 9,
  k: 0,
};

export function toDests(chess: Chess): Dests {
  const dests: Dests = new Map();
  const moves = chess.moves({ verbose: true });
  for (const m of moves) {
    const from = m.from as Key;
    const to = m.to as Key;
    const existing = dests.get(from);
    if (existing) {
      if (!existing.includes(to)) existing.push(to);
    } else {
      dests.set(from, [to]);
    }
  }
  return dests;
}

export function getTurnColor(chess: Chess): Color {
  return chess.turn() === 'w' ? 'white' : 'black';
}

export function isPromotionMove(chess: Chess, from: string, to: string): boolean {
  const piece = chess.get(from as Square);
  if (!piece || piece.type !== 'p') return false;
  return (piece.color === 'w' && to[1] === '8') || (piece.color === 'b' && to[1] === '1');
}

export function promotionToChessJs(piece: PromotionPiece): 'q' | 'r' | 'b' | 'n' {
  switch (piece) {
    case 'queen':
      return 'q';
    case 'rook':
      return 'r';
    case 'bishop':
      return 'b';
    case 'knight':
      return 'n';
  }
}

export function evaluateFen(fen: string): number {
  const chess = new Chess(fen);
  const board = chess.board();
  let score = 0;

  for (let r = 0; r < 8; r++) {
    for (let c = 0; c < 8; c++) {
      const cell = board[r][c];
      if (!cell) continue;
      const val = PIECE_VALUES[cell.type] ?? 0;
      const centerDist = Math.abs(3.5 - r) + Math.abs(3.5 - c);
      const centerBonus = cell.type !== 'k' ? Math.max(0, (4 - centerDist) * 0.08) : 0;
      score += cell.color === 'w' ? val + centerBonus : -(val + centerBonus);
    }
  }
  return score;
}

export function getCapturedFromFen(fen: string): { whiteCaptured: string[]; blackCaptured: string[] } {
  const initial: Record<string, number> = { p: 8, n: 2, b: 2, r: 2, q: 1 };
  const whiteLeft: Record<string, number> = { p: 0, n: 0, b: 0, r: 0, q: 0 };
  const blackLeft: Record<string, number> = { p: 0, n: 0, b: 0, r: 0, q: 0 };

  const chess = new Chess(fen);
  for (const row of chess.board()) {
    for (const cell of row) {
      if (!cell || cell.type === 'k') continue;
      if (cell.color === 'w') whiteLeft[cell.type] += 1;
      else blackLeft[cell.type] += 1;
    }
  }

  const order = ['q', 'r', 'b', 'n', 'p'];
  const whiteCaptured: string[] = []; // black pieces captured by white
  const blackCaptured: string[] = []; // white pieces captured by black

  for (const type of order) {
    const missingBlack = Math.max(0, initial[type] - blackLeft[type]);
    for (let i = 0; i < missingBlack; i++) whiteCaptured.push(`b${type.toUpperCase()}`);
    const missingWhite = Math.max(0, initial[type] - whiteLeft[type]);
    for (let i = 0; i < missingWhite; i++) blackCaptured.push(`w${type.toUpperCase()}`);
  }

  return { whiteCaptured, blackCaptured };
}

export function formatServerMove(m: MoveResponse): string {
  if (m.move_type === 'castling_kingside') return m.is_checkmate ? 'O-O#' : m.is_check ? 'O-O+' : 'O-O';
  if (m.move_type === 'castling_queenside') return m.is_checkmate ? 'O-O-O#' : m.is_check ? 'O-O-O+' : 'O-O-O';

  const letterMap: Record<MoveResponse['figure_name'], string> = {
    king: 'K',
    queen: 'Q',
    rook: 'R',
    bishop: 'B',
    knight: 'N',
    pawn: '',
  };
  const sep = m.move_type === 'capture' || m.move_type === 'en_passant' || m.move_type === 'capture_promotion' ? 'x' : '-';
  const promo = m.promotion_piece ? `=${letterMap[m.promotion_piece]}` : '';
  const suffix = m.is_checkmate ? '#' : m.is_check ? '+' : '';
  return `${letterMap[m.figure_name]}${m.from_square}${sep}${m.to_square}${promo}${suffix}`;
}

export function pickSimpleBotMove(chess: Chess): { from: string; to: string; promotion?: 'q' } | null {
  const moves = chess.moves({ verbose: true });
  if (moves.length === 0) return null;

  const isBlack = chess.turn() === 'b';
  let bestScore = isBlack ? Infinity : -Infinity;
  let best = moves[0];

  for (const m of moves) {
    const clone = new Chess(chess.fen());
    clone.move(m);
    const score = evaluateFen(clone.fen()) + (Math.random() - 0.5) * 0.25;
    if ((isBlack && score < bestScore) || (!isBlack && score > bestScore)) {
      bestScore = score;
      best = m;
    }
  }

  return {
    from: best.from,
    to: best.to,
    promotion: best.isPromotion() ? 'q' : undefined,
  };
}

export function getPlayerSide(
  userId: string | undefined,
  whiteId: string | null,
  blackId: string | null,
): ChessColor | null {
  if (!userId) return null;
  if (userId === whiteId) return 'white';
  if (userId === blackId) return 'black';
  return null;
}
