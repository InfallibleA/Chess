from uuid import UUID

from app.core.context import Context
from app.core.engines.database import Transaction
from app.core.repositories.base_repository import BaseRepository
from app.game.enums import EChessColor, EFigureName
from app.game.model.figure import Figure
from app.game.model.move import Move
from app.game.schema.move import MoveCreateInternalSchema, MoveDbSchema, MoveResponseSchema


class MovesRepository(BaseRepository):
    """Репозиторий для записи и чтения ходов партии."""

    def __init__(self, *, transaction: Transaction, context: Context) -> None:
        super().__init__(model_class=Move, transaction=transaction, context=context)

    async def create_one(
        self,
        *,
        data: MoveCreateInternalSchema,
        figure_name: EFigureName,
        figure_color: EChessColor,
    ) -> MoveResponseSchema:
        """Сохраняет совершённый ход и возвращает его с данными фигуры."""
        created = await self._create_one(data, MoveDbSchema)
        return MoveResponseSchema(
            **created.model_dump(),
            figure_name=figure_name,
            figure_color=figure_color,
        )

    async def get_list_by_lobby(self, *, lobby_id: UUID) -> list[MoveResponseSchema]:
        """Возвращает историю ходов лобби в хронологическом порядке с данными фигур."""
        columns = (
            *Move.__table__.columns,
            Figure.name.label("figure_name"),
            Figure.color.label("figure_color"),
        )
        return await self._get_list(
            Move.lobby_id == lobby_id,
            schema=MoveResponseSchema,
            columns=columns,
            transform_query=lambda query: query.join(Figure, Move.figure_id == Figure.id).order_by(
                Move.created_at.asc(), Move.id.asc()
            ),
        )
