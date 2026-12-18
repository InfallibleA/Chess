from datetime import datetime
from uuid import UUID

from pydantic import Field

from app.core.schemes.base import AppBaseModel
from app.game.enums import EChessColor, EFigureName, ELobbyStatus, EMoveType, EPromotionPiece


class MoveCreateSchema(AppBaseModel):
    """Запрос на совершение хода."""

    from_square: str = Field(min_length=2, max_length=2, examples=["e2"])
    """Исходная клетка в алгебраической нотации (например, `e2`)."""

    to_square: str = Field(min_length=2, max_length=2, examples=["e4"])
    """Целевая клетка в алгебраической нотации (например, `e4`)."""

    promotion_piece: EPromotionPiece | None = None
    """Фигура превращения пешки (`queen`, `rook`, `bishop`, `knight`)."""


class MoveCreateInternalSchema(AppBaseModel):
    """Внутренняя схема сохранения хода в БД."""

    lobby_id: UUID
    user_id: UUID
    figure_id: UUID
    from_square: str
    to_square: str
    move_type: EMoveType
    promotion_piece: str | None = None
    fen_before: str
    fen_after: str
    is_check: bool
    is_checkmate: bool


class MoveDbSchema(AppBaseModel):
    """Представление строки таблицы `moves`."""

    id: UUID
    lobby_id: UUID
    user_id: UUID
    figure_id: UUID
    from_square: str
    to_square: str
    move_type: EMoveType
    promotion_piece: EPromotionPiece | None = None
    fen_before: str
    fen_after: str
    is_check: bool
    is_checkmate: bool
    created_at: datetime


class MoveResponseSchema(MoveDbSchema):
    """Информация о совершённом ходе с данными фигуры."""

    figure_name: EFigureName
    figure_color: EChessColor


class MoveMakeResponseSchema(MoveResponseSchema):
    """Ответ эндпоинта совершения хода: сам ход и обновлённое состояние партии."""

    lobby_status: ELobbyStatus
    turn: EChessColor
    result: str | None = None
    winner_side: EChessColor | None = None
    winner_id: UUID | None = None
    winner_login: str | None = None
