"""Обёртка над библиотекой python-chess для валидации ходов и работы с позицией.

Вся логика шахматных правил (легальность хода, шах, мат, пат, рокировка,
взятие на проходе, превращение пешки, условия ничьей) делегируется `python-chess`.
"""

from dataclasses import dataclass

import chess

from app.core.exceptions import ValidationException
from app.game.enums import EChessColor, EFigureName, EMoveType, EPromotionPiece

_PIECE_TYPE_TO_FIGURE: dict[chess.PieceType, EFigureName] = {
    chess.KING: EFigureName.KING,
    chess.QUEEN: EFigureName.QUEEN,
    chess.ROOK: EFigureName.ROOK,
    chess.BISHOP: EFigureName.BISHOP,
    chess.KNIGHT: EFigureName.KNIGHT,
    chess.PAWN: EFigureName.PAWN,
}

_PROMOTION_TO_PIECE_TYPE: dict[EPromotionPiece, chess.PieceType] = {
    EPromotionPiece.QUEEN: chess.QUEEN,
    EPromotionPiece.ROOK: chess.ROOK,
    EPromotionPiece.BISHOP: chess.BISHOP,
    EPromotionPiece.KNIGHT: chess.KNIGHT,
}


@dataclass(frozen=True)
class ChessMoveResult:
    """Результат валидации и применения хода к позиции."""

    from_square: str
    to_square: str
    figure_name: EFigureName
    figure_color: EChessColor
    move_type: EMoveType
    promotion_piece: EPromotionPiece | None
    fen_before: str
    fen_after: str
    next_turn: EChessColor
    is_check: bool
    is_checkmate: bool
    is_game_over: bool
    result: str | None


class ChessEngine:
    """Шахматный движок на базе `python-chess`."""

    @staticmethod
    def starting_fen() -> str:
        """Возвращает стартовую позицию доски в формате FEN."""
        return chess.STARTING_FEN

    @staticmethod
    def apply_move(
        *,
        fen: str,
        from_square: str,
        to_square: str,
        promotion_piece: EPromotionPiece | None = None,
    ) -> ChessMoveResult:
        """Валидирует ход по правилам шахмат и возвращает обновлённую позицию.

        Args:
            fen: Текущая позиция доски в формате FEN.
            from_square: Исходная клетка (например, ``e2``).
            to_square: Целевая клетка (например, ``e4``).
            promotion_piece: Фигура превращения пешки, если применимо.

        Returns:
            ChessMoveResult с новым FEN, типом хода и статусом партии.

        Raises:
            ValidationException: Если позиция, клетки или сам ход недопустимы.
        """
        try:
            board = chess.Board(fen)
        except ValueError as err:
            raise ValidationException(detail="Некорректная FEN-позиция доски.") from err

        from_name = from_square.strip().lower()
        to_name = to_square.strip().lower()

        try:
            from_sq = chess.parse_square(from_name)
            to_sq = chess.parse_square(to_name)
        except ValueError as err:
            raise ValidationException(detail=f"Некорректная нотация клетки: '{from_square}' -> '{to_square}'.") from err

        promotion_type = _PROMOTION_TO_PIECE_TYPE[promotion_piece] if promotion_piece is not None else None
        move = chess.Move(from_sq, to_sq, promotion=promotion_type)

        if move not in board.legal_moves:
            if promotion_piece is None and any(
                legal.from_square == from_sq and legal.to_square == to_sq and legal.promotion is not None
                for legal in board.legal_moves
            ):
                raise ValidationException(
                    detail="Для превращения пешки необходимо указать promotion_piece (queen, rook, bishop, knight)."
                )
            raise ValidationException(detail="Недопустимый ход по правилам шахмат.")

        piece = board.piece_at(from_sq)
        if piece is None:
            raise ValidationException(detail="На исходной клетке отсутствует фигура.")

        figure_name = _PIECE_TYPE_TO_FIGURE[piece.piece_type]
        figure_color = EChessColor.WHITE if piece.color == chess.WHITE else EChessColor.BLACK
        move_type = _classify_move(board=board, move=move)
        fen_before = board.fen()

        board.push(move)

        fen_after = board.fen()
        next_turn = EChessColor.WHITE if board.turn == chess.WHITE else EChessColor.BLACK
        is_check = board.is_check()
        is_checkmate = board.is_checkmate()
        outcome = board.outcome()
        is_game_over = outcome is not None
        result = outcome.result() if outcome is not None else None

        return ChessMoveResult(
            from_square=from_name,
            to_square=to_name,
            figure_name=figure_name,
            figure_color=figure_color,
            move_type=move_type,
            promotion_piece=promotion_piece,
            fen_before=fen_before,
            fen_after=fen_after,
            next_turn=next_turn,
            is_check=is_check,
            is_checkmate=is_checkmate,
            is_game_over=is_game_over,
            result=result,
        )


def _classify_move(*, board: chess.Board, move: chess.Move) -> EMoveType:
    """Определяет тип хода до его применения к доске."""
    if board.is_kingside_castling(move):
        return EMoveType.CASTLING_KINGSIDE
    if board.is_queenside_castling(move):
        return EMoveType.CASTLING_QUEENSIDE
    if board.is_en_passant(move):
        return EMoveType.EN_PASSANT
    if move.promotion is not None:
        return EMoveType.CAPTURE_PROMOTION if board.is_capture(move) else EMoveType.PROMOTION
    if board.is_capture(move):
        return EMoveType.CAPTURE
    return EMoveType.NORMAL
