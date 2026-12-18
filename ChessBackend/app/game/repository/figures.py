from app.core.context import Context
from app.core.engines.database import Transaction
from app.core.exceptions import InternalServerException
from app.core.repositories.base_repository import BaseRepository
from app.game.enums import EChessColor, EFigureName
from app.game.model.figure import Figure
from app.game.schema.figure import FigureResponseSchema


class FiguresRepository(BaseRepository):
    """Репозиторий справочника шахматных фигур."""

    def __init__(self, *, transaction: Transaction, context: Context) -> None:
        super().__init__(model_class=Figure, transaction=transaction, context=context)

    async def get_all(self) -> list[FigureResponseSchema]:
        """Возвращает полный справочник фигур (12 записей)."""
        db_model = self._model_class
        return await self._get_list(
            schema=FigureResponseSchema,
            scalars=True,
            transform_query=lambda query: query.order_by(db_model.color.asc(), db_model.name.asc()),
        )

    async def get_by_name_and_color(self, *, name: EFigureName, color: EChessColor) -> FigureResponseSchema:
        """Возвращает запись фигуры по названию и цвету."""
        db_model = self._model_class
        figures = await self._get_list(
            db_model.name == name.value,
            db_model.color == color,
            schema=FigureResponseSchema,
            scalars=True,
        )
        if not figures:
            raise InternalServerException(
                detail=f"Фигура '{color.value} {name.value}' не найдена в справочнике figures."
            )
        return figures[0]
