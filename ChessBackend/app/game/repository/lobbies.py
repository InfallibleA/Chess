from collections.abc import Callable
from typing import Any
from uuid import UUID

from sqlalchemy import Select, exists, or_, select
from sqlalchemy.orm import aliased

from app.core.context import Context
from app.core.engines.database import Transaction
from app.core.repositories.base_repository import BaseRepository
from app.game.enums import ELobbyStatus
from app.game.model.lobby import Lobby
from app.game.model.lobby_participant import LobbyParticipant
from app.game.schema.lobby import LobbyCreateInternalSchema, LobbyResponseSchema
from app.users.model.user import User


def _lobby_with_logins_spec() -> tuple[tuple[Any, ...], Callable[[Select], Select]]:
    """Возвращает список колонок и join-преобразование для выборки лобби с логинами создателя и игроков."""
    creator_user = aliased(User)
    white_user = aliased(User)
    black_user = aliased(User)
    columns = (
        *Lobby.__table__.columns,
        creator_user.login.label("creator_login"),
        white_user.login.label("player_white_login"),
        black_user.login.label("player_black_login"),
    )

    def _join_logins(query: Select) -> Select:
        return (
            query.outerjoin(creator_user, Lobby.creator_id == creator_user.id)
            .outerjoin(white_user, Lobby.player_white_id == white_user.id)
            .outerjoin(black_user, Lobby.player_black_id == black_user.id)
        )

    return columns, _join_logins


class LobbiesRepository(BaseRepository):
    """Репозиторий для работы с шахматными лобби."""

    def __init__(self, *, transaction: Transaction, context: Context) -> None:
        super().__init__(model_class=Lobby, transaction=transaction, context=context)

    async def create_one(self, *, data: LobbyCreateInternalSchema, creator_id: UUID) -> LobbyResponseSchema:
        """Создаёт новое лобби от указанного пользователя и возвращает его с логинами."""
        async with self.transaction.atomic():
            created = await self._create_one(data, LobbyResponseSchema, creator_id=creator_id)
            return await self.get_one(pk=created.id)

    async def get_one(self, *, pk: UUID, for_update: bool = False) -> LobbyResponseSchema:
        """Возвращает лобби по ID (с логинами при обычном чтении) или бросает 404."""
        if for_update:
            return await self._get_one(pk, LobbyResponseSchema, scalars=True, for_update=True)

        columns, join_logins = _lobby_with_logins_spec()
        return await self._get_one(
            pk,
            LobbyResponseSchema,
            columns=columns,
            transform_query=join_logins,
        )

    async def get_waiting_list(self) -> list[LobbyResponseSchema]:
        """Возвращает список лобби в статусе waiting для присоединения."""
        columns, join_logins = _lobby_with_logins_spec()
        return await self._get_list(
            Lobby.status == ELobbyStatus.WAITING,
            schema=LobbyResponseSchema,
            columns=columns,
            transform_query=lambda query: join_logins(query).order_by(Lobby.created_at.desc()),
        )

    async def get_user_lobbies(
        self,
        *,
        user_id: UUID,
        status: ELobbyStatus | None = None,
    ) -> list[LobbyResponseSchema]:
        """Возвращает партии, в которых участвует пользователь (включая созданные и зону ожидания)."""
        columns, join_logins = _lobby_with_logins_spec()
        is_participant = exists(
            select(1).where(
                LobbyParticipant.lobby_id == Lobby.id,
                LobbyParticipant.user_id == user_id,
            )
        )
        conditions = [
            or_(
                Lobby.creator_id == user_id,
                Lobby.player_white_id == user_id,
                Lobby.player_black_id == user_id,
                is_participant,
            )
        ]
        if status is not None:
            conditions.append(Lobby.status == status)

        return await self._get_list(
            *conditions,
            schema=LobbyResponseSchema,
            columns=columns,
            transform_query=lambda query: join_logins(query).order_by(Lobby.updated_at.desc()),
        )

    async def update_one(self, *, pk: UUID, values: dict[str, Any]) -> LobbyResponseSchema:
        """Обновляет поля лобби и возвращает актуальное состояние с логинами игроков."""
        await self._update_one(pk, values)
        return await self.get_one(pk=pk)
