from uuid import UUID

from app.core.schemes.base import AppBaseModel
from app.game.enums import EChessColor, EFigureName


class FigureResponseSchema(AppBaseModel):
    """Запись справочника шахматных фигур."""

    id: UUID
    name: EFigureName
    color: EChessColor
