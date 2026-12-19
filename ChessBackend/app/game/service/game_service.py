from typing import TYPE_CHECKING, Any
from uuid import UUID

from app.core.engines.database import Transaction
from app.core.exceptions import (
    ConflictException,
    ForbiddenException,
    ValidationException,
)
from app.game.chess_engine import ChessEngine
from app.game.enums import EChessColor, ELobbyStatus
from app.game.events import ELobbyEventType, LobbyEventsBroker
from app.game.repository.figures import FiguresRepository
from app.game.repository.lobbies import LobbiesRepository
from app.game.repository.lobby_participants import LobbyParticipantsRepository
from app.game.repository.moves import MovesRepository
from app.game.schema.figure import FigureResponseSchema
from app.game.schema.lobby import (
    LobbyCreateInternalSchema,
    LobbyJoinSchema,
    LobbyReadySchema,
    LobbyResponseSchema,
    LobbySideSelectSchema,
)
from app.game.schema.move import (
    MoveCreateInternalSchema,
    MoveCreateSchema,
    MoveMakeResponseSchema,
    MoveResponseSchema,
)
from app.users.schema.users import UserResponseSchema
from app.users.service.users import UsersService

if TYPE_CHECKING:
    from app.game.presence import LobbyPresenceManager


class GameService:
    """Бизнес-логика шахматных лобби, выбора сторон, готовности и игрового процесса."""

    def __init__(
        self,
        *,
        transaction: Transaction,
        lobbies_repository: LobbiesRepository,
        participants_repository: LobbyParticipantsRepository,
        moves_repository: MovesRepository,
        figures_repository: FiguresRepository,
        users_service: UsersService,
        chess_engine: ChessEngine,
        events_broker: LobbyEventsBroker,
        presence_manager: "LobbyPresenceManager | None" = None,
    ) -> None:
        self._transaction = transaction
        self._lobbies_repository = lobbies_repository
        self._participants_repository = participants_repository
        self._moves_repository = moves_repository
        self._figures_repository = figures_repository
        self._users_service = users_service
        self._chess_engine = chess_engine
        self._events_broker = events_broker
        self._presence_manager = presence_manager

    async def get_figures(self) -> list[FigureResponseSchema]:
        """Возвращает справочник шахматных фигур."""
        return await self._figures_repository.get_all()

    async def create_lobby(self, *, user: UserResponseSchema) -> LobbyResponseSchema:
        """Создаёт пустое лобби от лица пользователя; запрещает иметь больше одного созданного лобби."""
        async with self._transaction.atomic():
            db_user = await self._users_service.get_one(pk=user.id, for_update=True)
            if db_user.is_lobby_created:
                raise ConflictException(
                    detail="Вы уже создали лобби. Завершите или покиньте текущее, прежде чем создавать новое."
                )

            lobby = await self._lobbies_repository.create_one(
                data=LobbyCreateInternalSchema(
                    player_white_id=None,
                    player_black_id=None,
                    fen=self._chess_engine.starting_fen(),
                ),
                creator_id=db_user.id,
            )
            await self._participants_repository.ensure_participant(lobby_id=lobby.id, user_id=db_user.id)
            await self._users_service.set_lobby_created(pk=db_user.id, created=True)
            return await self._attach_waiting_players(lobby)

    async def get_waiting_lobbies(self) -> list[LobbyResponseSchema]:
        """Возвращает список лобби со статусом waiting для присоединения."""
        lobbies = await self._lobbies_repository.get_waiting_list()
        return await self._attach_waiting_players_many(lobbies)

    async def get_my_lobbies(
        self,
        *,
        user: UserResponseSchema,
        status: ELobbyStatus | None = None,
    ) -> list[LobbyResponseSchema]:
        """Возвращает список партий текущего пользователя (включая созданные и зону ожидания)."""
        lobbies = await self._lobbies_repository.get_user_lobbies(user_id=user.id, status=status)
        return await self._attach_waiting_players_many(lobbies)

    async def get_lobby(self, *, lobby_id: UUID) -> LobbyResponseSchema:
        """Возвращает текущее состояние лобби."""
        lobby = await self._lobbies_repository.get_one(pk=lobby_id)
        return await self._attach_waiting_players(lobby)

    async def join_lobby(
        self,
        *,
        lobby_id: UUID,
        user: UserResponseSchema,
        data: LobbyJoinSchema,
    ) -> LobbyResponseSchema:
        """Присоединяет игрока к лобби (в зону ожидания или сразу на свободную сторону).

        Запрещает вход в чужое лобби, если у пользователя уже есть созданное им лобби.
        Статус остаётся `waiting` до подтверждения готовности обоих игроков через `/ready`.
        """
        async with self._transaction.atomic():
            lobby = await self._lobbies_repository.get_one(pk=lobby_id, for_update=True)
            db_user = await self._users_service.get_one(pk=user.id, for_update=True)

            if db_user.is_lobby_created and lobby.creator_id != db_user.id:
                raise ConflictException(
                    detail="Нельзя войти в чужое лобби, пока у вас есть собственное созданное лобби."
                )
            if lobby.status is not ELobbyStatus.WAITING:
                raise ConflictException(detail="Лобби недоступно для присоединения: партия уже идёт или завершена.")

            await self._participants_repository.ensure_participant(lobby_id=lobby_id, user_id=db_user.id)

            if data.side is not None:
                update_values = self._compute_side_update(lobby=lobby, user_id=db_user.id, side=data.side)
                if update_values:
                    updated_lobby = await self._lobbies_repository.update_one(pk=lobby_id, values=update_values)
                else:
                    updated_lobby = await self._lobbies_repository.get_one(pk=lobby_id)
            else:
                updated_lobby = await self._lobbies_repository.get_one(pk=lobby_id)

            enriched = await self._attach_waiting_players(updated_lobby)

        await self._events_broker.publish(
            lobby_id=lobby_id,
            event=ELobbyEventType.PLAYER_JOINED,
            data={"lobby": enriched.model_dump(mode="json")},
        )
        return enriched

    async def select_side(
        self,
        *,
        lobby_id: UUID,
        user: UserResponseSchema,
        data: LobbySideSelectSchema,
    ) -> LobbyResponseSchema:
        """Перемещает игрока за белых, чёрных или обратно в зону ожидания (`side=null`)."""
        async with self._transaction.atomic():
            lobby = await self._lobbies_repository.get_one(pk=lobby_id, for_update=True)
            db_user = await self._users_service.get_one(pk=user.id, for_update=True)

            if db_user.is_lobby_created and lobby.creator_id != db_user.id:
                raise ConflictException(
                    detail="Нельзя участвовать в чужом лобби, пока у вас есть собственное созданное лобби."
                )
            if lobby.status is not ELobbyStatus.WAITING:
                raise ConflictException(detail="Нельзя менять сторону после начала партии.")

            await self._participants_repository.ensure_participant(lobby_id=lobby_id, user_id=db_user.id)
            update_values = self._compute_side_update(lobby=lobby, user_id=db_user.id, side=data.side)

            if update_values:
                updated_lobby = await self._lobbies_repository.update_one(pk=lobby_id, values=update_values)
            else:
                updated_lobby = await self._lobbies_repository.get_one(pk=lobby_id)

            enriched = await self._attach_waiting_players(updated_lobby)

        await self._events_broker.publish(
            lobby_id=lobby_id,
            event=ELobbyEventType.SIDE_CHANGED,
            data={"lobby": enriched.model_dump(mode="json")},
        )
        return enriched

    async def set_ready(
        self,
        *,
        lobby_id: UUID,
        user: UserResponseSchema,
        data: LobbyReadySchema,
    ) -> LobbyResponseSchema:
        """Устанавливает готовность игрока. Когда оба игрока заняли стороны и готовы — запускает партию."""
        async with self._transaction.atomic():
            lobby = await self._lobbies_repository.get_one(pk=lobby_id, for_update=True)

            if lobby.status is not ELobbyStatus.WAITING:
                raise ConflictException(detail="Партия уже началась или завершена.")

            white_ready = lobby.white_ready
            black_ready = lobby.black_ready

            if user.id == lobby.player_white_id:
                white_ready = data.ready
                update_values: dict[str, Any] = {"white_ready": white_ready}
            elif user.id == lobby.player_black_id:
                black_ready = data.ready
                update_values = {"black_ready": black_ready}
            else:
                raise ValidationException(
                    detail="Чтобы подтвердить готовность, сначала выберите сторону (белые или чёрные)."
                )

            both_seated = lobby.player_white_id is not None and lobby.player_black_id is not None
            game_started = both_seated and white_ready and black_ready
            if game_started:
                update_values["status"] = ELobbyStatus.ACTIVE

            updated_lobby = await self._lobbies_repository.update_one(pk=lobby_id, values=update_values)
            enriched = await self._attach_waiting_players(updated_lobby)

        event_type = ELobbyEventType.GAME_STARTED if game_started else ELobbyEventType.READY_CHANGED
        await self._events_broker.publish(
            lobby_id=lobby_id,
            event=event_type,
            data={"lobby": enriched.model_dump(mode="json")},
        )
        return enriched

    async def leave_lobby(
        self,
        *,
        lobby_id: UUID,
        user: UserResponseSchema,
    ) -> LobbyResponseSchema:
        """Выводит игрока из лобби.

        В статусе `waiting` освобождает сторону и сбрасывает готовность; если выходит
        создатель лобби или комната становится полностью пустой — лобби закрывается (`finished`),
        `is_lobby_created` сбрасывается и рассылается событие `lobby_closed`.
        """
        closed_reason: str | None = None
        closed_message: str | None = None

        async with self._transaction.atomic():
            lobby = await self._lobbies_repository.get_one(pk=lobby_id, for_update=True)

            if lobby.status is ELobbyStatus.ACTIVE and user.id in (lobby.player_white_id, lobby.player_black_id):
                raise ValidationException(detail="Нельзя просто покинуть активную партию: используйте сдачу (/resign).")

            await self._participants_repository.remove_participant(lobby_id=lobby_id, user_id=user.id)

            update_values: dict[str, Any] = {}
            if lobby.status is ELobbyStatus.WAITING:
                remaining_white = None if user.id == lobby.player_white_id else lobby.player_white_id
                remaining_black = None if user.id == lobby.player_black_id else lobby.player_black_id
                remaining_map = await self._participants_repository.get_participants_map(lobby_ids=[lobby_id])
                remaining_participants = remaining_map.get(lobby_id, [])
                is_empty = not remaining_participants and remaining_white is None and remaining_black is None

                if user.id == lobby.creator_id or is_empty:
                    update_values = {
                        "status": ELobbyStatus.FINISHED,
                        "result": "abandoned",
                        "player_white_id": None,
                        "player_black_id": None,
                        "white_ready": False,
                        "black_ready": False,
                    }
                    await self._users_service.set_lobby_created(pk=lobby.creator_id, created=False)
                    closed_reason = "creator_left" if user.id == lobby.creator_id else "empty_lobby"
                    closed_message = (
                        "Лобби закрыто: создатель покинул комнату."
                        if user.id == lobby.creator_id
                        else "Лобби закрыто: все участники покинули комнату."
                    )
                else:
                    if user.id == lobby.player_white_id:
                        update_values["player_white_id"] = None
                        update_values["white_ready"] = False
                    if user.id == lobby.player_black_id:
                        update_values["player_black_id"] = None
                        update_values["black_ready"] = False

            if update_values:
                updated_lobby = await self._lobbies_repository.update_one(pk=lobby_id, values=update_values)
            else:
                updated_lobby = await self._lobbies_repository.get_one(pk=lobby_id)

            enriched = await self._attach_waiting_players(updated_lobby)

        if closed_reason is not None:
            if self._presence_manager is not None:
                await self._presence_manager.clear_lobby_presence(lobby_id=lobby_id)
            await self._events_broker.publish(
                lobby_id=lobby_id,
                event=ELobbyEventType.LOBBY_CLOSED,
                data={
                    "lobby": enriched.model_dump(mode="json"),
                    "reason": closed_reason,
                    "message": closed_message,
                },
            )
        else:
            await self._events_broker.publish(
                lobby_id=lobby_id,
                event=ELobbyEventType.PLAYER_LEFT,
                data={"lobby": enriched.model_dump(mode="json")},
            )
        return enriched

    async def close_abandoned_lobby(
        self,
        *,
        lobby_id: UUID,
        reason: str,
        message: str,
    ) -> LobbyResponseSchema | None:
        """Принудительно закрывает активное или ожидающее лобби (например, после 20с таймаута игрока)."""
        async with self._transaction.atomic():
            lobby = await self._lobbies_repository.get_one(pk=lobby_id, for_update=True)
            if lobby.status is ELobbyStatus.FINISHED:
                return None

            updated_lobby = await self._lobbies_repository.update_one(
                pk=lobby_id,
                values={
                    "status": ELobbyStatus.FINISHED,
                    "result": "abandoned",
                    "white_ready": False,
                    "black_ready": False,
                },
            )
            await self._users_service.set_lobby_created(pk=lobby.creator_id, created=False)
            enriched = await self._attach_waiting_players(updated_lobby)

        if self._presence_manager is not None:
            await self._presence_manager.clear_lobby_presence(lobby_id=lobby_id)

        await self._events_broker.publish(
            lobby_id=lobby_id,
            event=ELobbyEventType.LOBBY_CLOSED,
            data={
                "lobby": enriched.model_dump(mode="json"),
                "reason": reason,
                "message": message,
            },
        )
        return enriched

    async def handle_waiting_player_timeout(
        self,
        *,
        lobby_id: UUID,
        user_id: UUID,
        login: str,
    ) -> LobbyResponseSchema | None:
        """Удаляет отключившегося игрока из комнаты ожидания по таймауту; если никого не осталось — закрывает лобби."""
        closed_reason: str | None = None
        closed_message: str | None = None

        async with self._transaction.atomic():
            lobby = await self._lobbies_repository.get_one(pk=lobby_id, for_update=True)
            if lobby.status is not ELobbyStatus.WAITING:
                return None

            await self._participants_repository.remove_participant(lobby_id=lobby_id, user_id=user_id)

            remaining_white = None if user_id == lobby.player_white_id else lobby.player_white_id
            remaining_black = None if user_id == lobby.player_black_id else lobby.player_black_id
            remaining_map = await self._participants_repository.get_participants_map(lobby_ids=[lobby_id])
            remaining_participants = remaining_map.get(lobby_id, [])
            is_empty = not remaining_participants and remaining_white is None and remaining_black is None

            update_values: dict[str, Any] = {}
            if user_id == lobby.creator_id or is_empty:
                update_values = {
                    "status": ELobbyStatus.FINISHED,
                    "result": "abandoned",
                    "player_white_id": None,
                    "player_black_id": None,
                    "white_ready": False,
                    "black_ready": False,
                }
                await self._users_service.set_lobby_created(pk=lobby.creator_id, created=False)
                closed_reason = "empty_lobby" if is_empty else "creator_disconnected"
                closed_message = (
                    "Лобби закрыто: все участники покинули комнату."
                    if is_empty
                    else f"Лобби закрыто: создатель @{login} отключился."
                )
            else:
                if user_id == lobby.player_white_id:
                    update_values["player_white_id"] = None
                    update_values["white_ready"] = False
                if user_id == lobby.player_black_id:
                    update_values["player_black_id"] = None
                    update_values["black_ready"] = False

            if update_values:
                updated_lobby = await self._lobbies_repository.update_one(pk=lobby_id, values=update_values)
            else:
                updated_lobby = await self._lobbies_repository.get_one(pk=lobby_id)

            enriched = await self._attach_waiting_players(updated_lobby)

        if closed_reason is not None:
            if self._presence_manager is not None:
                await self._presence_manager.clear_lobby_presence(lobby_id=lobby_id)
            await self._events_broker.publish(
                lobby_id=lobby_id,
                event=ELobbyEventType.LOBBY_CLOSED,
                data={
                    "lobby": enriched.model_dump(mode="json"),
                    "reason": closed_reason,
                    "message": closed_message,
                },
            )
        else:
            await self._events_broker.publish(
                lobby_id=lobby_id,
                event=ELobbyEventType.PLAYER_LEFT,
                data={"lobby": enriched.model_dump(mode="json")},
            )
        return enriched

    async def resign(
        self,
        *,
        lobby_id: UUID,
        user: UserResponseSchema,
    ) -> LobbyResponseSchema:
        """Фиксирует сдачу участника, завершает партию и освобождает флаг `is_lobby_created` создателя."""
        async with self._transaction.atomic():
            lobby = await self._lobbies_repository.get_one(pk=lobby_id, for_update=True)

            if user.id not in (lobby.player_white_id, lobby.player_black_id):
                raise ForbiddenException(detail="Сдаться может только участник лобби.")
            if lobby.status is ELobbyStatus.FINISHED:
                raise ValidationException(detail="Партия уже завершена.")
            if lobby.status is not ELobbyStatus.ACTIVE:
                raise ValidationException(detail="Нельзя сдаться: партия ещё не началась.")

            result = "0-1" if user.id == lobby.player_white_id else "1-0"
            updated_lobby = await self._lobbies_repository.update_one(
                pk=lobby_id,
                values={"status": ELobbyStatus.FINISHED, "result": result},
            )
            await self._users_service.set_lobby_created(pk=lobby.creator_id, created=False)
            enriched = await self._attach_waiting_players(updated_lobby)

        if self._presence_manager is not None:
            await self._presence_manager.clear_lobby_presence(lobby_id=lobby_id)

        await self._events_broker.publish(
            lobby_id=lobby_id,
            event=ELobbyEventType.RESIGNED,
            data={"lobby": enriched.model_dump(mode="json")},
        )
        return enriched

    async def make_move(
        self,
        *,
        lobby_id: UUID,
        user: UserResponseSchema,
        data: MoveCreateSchema,
    ) -> MoveMakeResponseSchema:
        """Валидирует и применяет ход, сохраняет его в БД и обновляет состояние лобби."""
        async with self._transaction.atomic():
            lobby = await self._lobbies_repository.get_one(pk=lobby_id, for_update=True)

            if lobby.status is ELobbyStatus.WAITING:
                raise ValidationException(detail="Партия ещё не началась: ожидание готовности игроков.")
            if lobby.status is ELobbyStatus.FINISHED:
                raise ValidationException(detail="Партия уже завершена.")
            if user.id not in (lobby.player_white_id, lobby.player_black_id):
                raise ForbiddenException(detail="Вы не являетесь участником этого лобби.")

            expected_player_id = lobby.player_white_id if lobby.turn is EChessColor.WHITE else lobby.player_black_id
            if user.id != expected_player_id:
                raise ValidationException(detail="Сейчас ход соперника.")

            move_result = self._chess_engine.apply_move(
                fen=lobby.fen,
                from_square=data.from_square,
                to_square=data.to_square,
                promotion_piece=data.promotion_piece,
            )

            figure = await self._figures_repository.get_by_name_and_color(
                name=move_result.figure_name,
                color=move_result.figure_color,
            )

            saved_move = await self._moves_repository.create_one(
                data=MoveCreateInternalSchema(
                    lobby_id=lobby_id,
                    user_id=user.id,
                    figure_id=figure.id,
                    from_square=move_result.from_square,
                    to_square=move_result.to_square,
                    move_type=move_result.move_type,
                    promotion_piece=(
                        move_result.promotion_piece.value if move_result.promotion_piece is not None else None
                    ),
                    fen_before=move_result.fen_before,
                    fen_after=move_result.fen_after,
                    is_check=move_result.is_check,
                    is_checkmate=move_result.is_checkmate,
                ),
                figure_name=move_result.figure_name,
                figure_color=move_result.figure_color,
            )

            lobby_updates: dict[str, object] = {
                "fen": move_result.fen_after,
                "turn": move_result.next_turn,
            }
            if move_result.is_game_over:
                lobby_updates["status"] = ELobbyStatus.FINISHED
                lobby_updates["result"] = move_result.result

            updated_lobby = await self._lobbies_repository.update_one(
                pk=lobby_id,
                values=lobby_updates,
            )
            if move_result.is_game_over:
                await self._users_service.set_lobby_created(pk=lobby.creator_id, created=False)
            enriched = await self._attach_waiting_players(updated_lobby)

        if move_result.is_game_over and self._presence_manager is not None:
            await self._presence_manager.clear_lobby_presence(lobby_id=lobby_id)

        await self._events_broker.publish(
            lobby_id=lobby_id,
            event=ELobbyEventType.MOVE,
            data={
                "lobby": enriched.model_dump(mode="json"),
                "move": saved_move.model_dump(mode="json"),
            },
        )

        return MoveMakeResponseSchema(
            **saved_move.model_dump(),
            lobby_status=enriched.status,
            turn=enriched.turn,
            result=enriched.result,
            winner_side=enriched.winner_side,
            winner_id=enriched.winner_id,
            winner_login=enriched.winner_login,
        )

    async def get_moves(self, *, lobby_id: UUID) -> list[MoveResponseSchema]:
        """Возвращает историю ходов указанного лобби."""
        await self._lobbies_repository.get_one(pk=lobby_id)
        return await self._moves_repository.get_list_by_lobby(lobby_id=lobby_id)

    @staticmethod
    def _compute_side_update(
        *,
        lobby: LobbyResponseSchema,
        user_id: UUID,
        side: EChessColor | None,
    ) -> dict[str, Any]:
        """Вычисляет изменения сторон и флагов готовности при выборе/смене стороны."""
        if side is EChessColor.WHITE:
            if lobby.player_white_id is not None and lobby.player_white_id != user_id:
                raise ValidationException(detail="Белая сторона уже занята.")
            if lobby.player_white_id == user_id:
                return {}
            updates: dict[str, Any] = {"player_white_id": user_id, "white_ready": False}
            if lobby.player_black_id == user_id:
                updates["player_black_id"] = None
                updates["black_ready"] = False
            return updates

        if side is EChessColor.BLACK:
            if lobby.player_black_id is not None and lobby.player_black_id != user_id:
                raise ValidationException(detail="Чёрная сторона уже занята.")
            if lobby.player_black_id == user_id:
                return {}
            updates = {"player_black_id": user_id, "black_ready": False}
            if lobby.player_white_id == user_id:
                updates["player_white_id"] = None
                updates["white_ready"] = False
            return updates

        # side is None — вернуться в зону ожидания
        updates = {}
        if lobby.player_white_id == user_id:
            updates["player_white_id"] = None
            updates["white_ready"] = False
        if lobby.player_black_id == user_id:
            updates["player_black_id"] = None
            updates["black_ready"] = False
        return updates

    async def _attach_waiting_players(self, lobby: LobbyResponseSchema) -> LobbyResponseSchema:
        """Заполняет список `waiting_players` для одного лобби."""
        enriched = await self._attach_waiting_players_many([lobby])
        return enriched[0]

    async def _attach_waiting_players_many(self, lobbies: list[LobbyResponseSchema]) -> list[LobbyResponseSchema]:
        """Батч-запросом заполняет `waiting_players` (участников без выбранной стороны)."""
        if not lobbies:
            return []

        participants_map = await self._participants_repository.get_participants_map(
            lobby_ids=[lobby.id for lobby in lobbies]
        )
        result: list[LobbyResponseSchema] = []
        for lobby in lobbies:
            seated_ids = {pid for pid in (lobby.player_white_id, lobby.player_black_id) if pid is not None}
            waiting = [p for p in participants_map.get(lobby.id, []) if p.id not in seated_ids]
            result.append(lobby.model_copy(update={"waiting_players": waiting}))
        return result
