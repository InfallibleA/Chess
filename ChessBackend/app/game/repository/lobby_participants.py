from collections import defaultdict
from uuid import UUID

from app.core.context import Context
from app.core.engines.database import Transaction
from app.core.repositories.base_repository import BaseRepository
from app.game.model.lobby_participant import LobbyParticipant
from app.game.schema.lobby import LobbyParticipantCreateInternalSchema, LobbyParticipantSchema
from app.users.model.user import User


class LobbyParticipantsRepository(BaseRepository):
    """Репозиторий участников шахматного лобби (включая зону ожидания)."""

    def __init__(self, *, transaction: Transaction, context: Context) -> None:
        super().__init__(model_class=LobbyParticipant, transaction=transaction, context=context)

    async def ensure_participant(self, *, lobby_id: UUID, user_id: UUID) -> bool:
        """Добавляет пользователя в лобби, если его ещё нет. Возвращает True, если добавлен."""
        already_in = await self._exists(
            LobbyParticipant.lobby_id == lobby_id,
            LobbyParticipant.user_id == user_id,
        )
        if already_in:
            return False

        await self._create_one(
            LobbyParticipantCreateInternalSchema(lobby_id=lobby_id, user_id=user_id),
            LobbyParticipantCreateInternalSchema,
            creator_id=user_id,
        )
        return True

    async def remove_participant(self, *, lobby_id: UUID, user_id: UUID) -> bool:
        """Удаляет пользователя из списка участников лобби."""
        pks = await self._get_list(
            LobbyParticipant.lobby_id == lobby_id,
            LobbyParticipant.user_id == user_id,
            columns=(LobbyParticipant.id,),
            scalars=True,
        )
        if not pks:
            return False

        await self._delete_many(list(pks))
        return True

    async def get_participants_map(self, *, lobby_ids: list[UUID]) -> dict[UUID, list[LobbyParticipantSchema]]:
        """Возвращает карту `lobby_id -> [участники]` одним запросом с JOIN users."""
        if not lobby_ids:
            return {}

        rows = await self._get_list(
            LobbyParticipant.lobby_id.in_(lobby_ids),
            columns=(
                LobbyParticipant.lobby_id,
                User.id.label("user_id"),
                User.login.label("login"),
            ),
            transform_query=lambda query: query.join(User, LobbyParticipant.user_id == User.id).order_by(
                LobbyParticipant.created_at.asc(), LobbyParticipant.id.asc()
            ),
        )

        grouped: dict[UUID, list[LobbyParticipantSchema]] = defaultdict(list)
        for row in rows:
            grouped[row.lobby_id].append(LobbyParticipantSchema(id=row.user_id, login=row.login))
        return dict(grouped)
