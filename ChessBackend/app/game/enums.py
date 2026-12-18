from enum import StrEnum

STARTING_FEN = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1"


class EChessColor(StrEnum):
    """Цвет стороны / фигуры в шахматах."""

    WHITE = "white"
    BLACK = "black"


class EFigureName(StrEnum):
    """Название шахматной фигуры."""

    KING = "king"
    QUEEN = "queen"
    ROOK = "rook"
    BISHOP = "bishop"
    KNIGHT = "knight"
    PAWN = "pawn"


class ELobbyStatus(StrEnum):
    """Статус шахматного лобби."""

    WAITING = "waiting"
    ACTIVE = "active"
    FINISHED = "finished"


class EMoveType(StrEnum):
    """Тип совершённого хода."""

    NORMAL = "normal"
    CAPTURE = "capture"
    CASTLING_KINGSIDE = "castling_kingside"
    CASTLING_QUEENSIDE = "castling_queenside"
    EN_PASSANT = "en_passant"
    PROMOTION = "promotion"
    CAPTURE_PROMOTION = "capture_promotion"


class EPromotionPiece(StrEnum):
    """Допустимые фигуры для превращения пешки."""

    QUEEN = "queen"
    ROOK = "rook"
    BISHOP = "bishop"
    KNIGHT = "knight"
