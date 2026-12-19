"""Redis-менеджер онлайн-присутствия в лобби, 20-секундного таймера возврата и автозакрытия."""

import asyncio
import json
import logging
import time
from contextlib import suppress
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID, uuid4

from redis.asyncio import Redis
from redis.exceptions import RedisError
from sqlalchemy.ext.asyncio import AsyncEngine

from app.core.context import Context
from app.core.engines.database import Transaction
from app.core.exceptions import ObjectNotFoundException
from app.game.chess_engine import ChessEngine
from app.game.enums import ELobbyStatus
from app.game.events import ELobbyEventType, LobbyEventsBroker
from app.game.repository.figures import FiguresRepository
from app.game.repository.lobbies import LobbiesRepository
from app.game.repository.lobby_participants import LobbyParticipantsRepository
from app.game.repository.moves import MovesRepository
from app.users.repository.users import UsersRepository
from app.users.schema.users import UserResponseSchema
from app.users.service.users import UsersService

logger = logging.getLogger(__name__)

PRESENCE_CONN_TTL_SECONDS = 45
CLOSE_LOCK_TTL_SECONDS = 15


class LobbyPresenceManager:
    """Отслеживает активные SSE-соединения в лобби через Redis и запускает 20с таймер закрытия."""

    def __init__(
        self,
        *,
        redis_client: Redis,
        events_broker: LobbyEventsBroker,
        engine: AsyncEngine,
        chess_engine: ChessEngine,
        disconnect_timeout_seconds: int = 20,
    ) -> None:
        self._redis = redis_client
        self._events_broker = events_broker
        self._engine = engine
        self._chess_engine = chess_engine
        self._disconnect_timeout = max(5, disconnect_timeout_seconds)
        self._tasks: set[asyncio.Task[None]] = set()
        self._closed = False

    @staticmethod
    def _conns_key(lobby_id: UUID, user_id: UUID) -> str:
        return f"chess:lobby:{lobby_id}:conns:{user_id}"

    @staticmethod
    def _disconnects_key(lobby_id: UUID) -> str:
        return f"chess:lobby:{lobby_id}:disconnects"

    @staticmethod
    def _close_lock_key(lobby_id: UUID) -> str:
        return f"chess:lobby:{lobby_id}:close_lock"

    async def register_connection(self, *, lobby_id: UUID, user: UserResponseSchema) -> tuple[str, list[dict[str, Any]]]:
        """Регистрирует SSE-соединение игрока и отменяет активный таймер отключения, если он был."""
        conn_id = uuid4().hex
        now = time.time()
        conns_key = self._conns_key(lobby_id, user.id)

        try:
            await self._redis.zremrangebyscore(conns_key, "-inf", now)
            await self._redis.zadd(conns_key, {conn_id: now + PRESENCE_CONN_TTL_SECONDS})
            await self._redis.expire(conns_key, PRESENCE_CONN_TTL_SECONDS + 30)

            removed_disconnect = await self._redis.hdel(self._disconnects_key(lobby_id), str(user.id))
            timers = await self.get_disconnect_timers(lobby_id=lobby_id)
        except RedisError as err:
            logger.warning("Ошибка Redis при регистрации присутствия в лобби %s: %s", lobby_id, err)
            return conn_id, []

        if removed_disconnect:
            self._spawn(self._publish_reconnected(lobby_id=lobby_id, user=user, timers=timers))

        return conn_id, timers

    async def touch_connection(self, *, lobby_id: UUID, user_id: UUID, conn_id: str) -> None:
        """Продлевает TTL живого SSE-соединения (вызывается на keepalive)."""
        now = time.time()
        conns_key = self._conns_key(lobby_id, user_id)
        with suppress(RedisError):
            await self._redis.zremrangebyscore(conns_key, "-inf", now)
            await self._redis.zadd(conns_key, {conn_id: now + PRESENCE_CONN_TTL_SECONDS})
            await self._redis.expire(conns_key, PRESENCE_CONN_TTL_SECONDS + 30)

    def schedule_disconnect(self, *, lobby_id: UUID, user: UserResponseSchema, conn_id: str) -> None:
        """Планирует обработку разрыва SSE вне отменяемого генератора запроса."""
        if self._closed:
            return
        self._spawn(self._handle_disconnect(lobby_id=lobby_id, user=user, conn_id=conn_id))

    async def clear_lobby_presence(self, *, lobby_id: UUID) -> None:
        """Очищает активные таймеры отключений после завершения/закрытия лобби."""
        with suppress(RedisError):
            await self._redis.delete(self._disconnects_key(lobby_id))

    async def get_disconnect_timers(self, *, lobby_id: UUID) -> list[dict[str, Any]]:
        """Возвращает список текущих активных таймеров отключения игроков в лобби."""
        try:
            raw_map = await self._redis.hgetall(self._disconnects_key(lobby_id))
        except RedisError:
            return []

        now_iso = datetime.now(UTC)
        timers: list[dict[str, Any]] = []
        for raw_val in raw_map.values():
            try:
                item = json.loads(raw_val)
                deadline = datetime.fromisoformat(item["deadline_at"])
                if deadline > now_iso - timedelta(seconds=2):
                    timers.append(item)
            except (KeyError, TypeError, ValueError):
                continue
        return timers

    async def has_active_connection(self, *, lobby_id: UUID, user_id: UUID) -> bool:
        """Проверяет, есть ли у пользователя живое SSE-соединение в лобби на любой реплике."""
        conns_key = self._conns_key(lobby_id, user_id)
        now = time.time()
        try:
            await self._redis.zremrangebyscore(conns_key, "-inf", now)
            return int(await self._redis.zcard(conns_key)) > 0
        except RedisError:
            return False

    async def close(self) -> None:
        """Останавливает все фоновые задачи таймеров при выключении приложения."""
        self._closed = True
        for task in list(self._tasks):
            task.cancel()
        if self._tasks:
            await asyncio.gather(*self._tasks, return_exceptions=True)
        self._tasks.clear()

    def _spawn(self, coro: Any) -> None:
        task = asyncio.create_task(coro)
        self._tasks.add(task)
        task.add_done_callback(self._tasks.discard)

    def _build_background_game_service(self):
        from app.game.service.game_service import GameService

        transaction = Transaction(engine=self._engine)
        context = Context()
        users_service = UsersService(users_repository=UsersRepository(transaction=transaction, context=context))
        return GameService(
            transaction=transaction,
            lobbies_repository=LobbiesRepository(transaction=transaction, context=context),
            participants_repository=LobbyParticipantsRepository(transaction=transaction, context=context),
            moves_repository=MovesRepository(transaction=transaction, context=context),
            figures_repository=FiguresRepository(transaction=transaction, context=context),
            users_service=users_service,
            chess_engine=self._chess_engine,
            events_broker=self._events_broker,
            presence_manager=self,
        )

    async def _publish_reconnected(
        self,
        *,
        lobby_id: UUID,
        user: UserResponseSchema,
        timers: list[dict[str, Any]],
    ) -> None:
        try:
            game_service = self._build_background_game_service()
            lobby = await game_service.get_lobby(lobby_id=lobby_id)
            if lobby.status is ELobbyStatus.FINISHED:
                return
            await self._events_broker.publish(
                lobby_id=lobby_id,
                event=ELobbyEventType.PLAYER_RECONNECTED,
                data={
                    "lobby": lobby.model_dump(mode="json"),
                    "user_id": str(user.id),
                    "login": user.login,
                    "disconnect_timers": timers,
                },
            )
        except Exception as err:
            logger.debug("Не удалось опубликовать player_reconnected для лобби %s: %s", lobby_id, err)

    async def _handle_disconnect(self, *, lobby_id: UUID, user: UserResponseSchema, conn_id: str) -> None:
        conns_key = self._conns_key(lobby_id, user.id)
        now = time.time()
        try:
            await self._redis.zrem(conns_key, conn_id)
            await self._redis.zremrangebyscore(conns_key, "-inf", now)
            remaining = int(await self._redis.zcard(conns_key))
        except RedisError as err:
            logger.warning("Ошибка Redis при обработке отключения от лобби %s: %s", lobby_id, err)
            return

        if remaining > 0:
            return

        try:
            game_service = self._build_background_game_service()
            lobby = await game_service.get_lobby(lobby_id=lobby_id)
        except ObjectNotFoundException:
            return
        except Exception as err:
            logger.warning("Не удалось загрузить лобби %s при отключении игрока %s: %s", lobby_id, user.id, err)
            return

        if lobby.status is ELobbyStatus.FINISHED:
            return

        is_seated_player = user.id in (lobby.player_white_id, lobby.player_black_id)

        # В активной партии отслеживаем только двух сидящих игроков (зрители не закрывают партию)
        if lobby.status is ELobbyStatus.ACTIVE and not is_seated_player:
            return

        # В комнате ожидания проверяем, что пользователь действительно числится в лобби
        if lobby.status is ELobbyStatus.WAITING:
            participant_ids = {p.id for p in lobby.waiting_players}
            if not is_seated_player and user.id not in participant_ids and user.id != lobby.creator_id:
                return

        side: str | None = None
        if user.id == lobby.player_white_id:
            side = "white"
        elif user.id == lobby.player_black_id:
            side = "black"

        deadline_at = (datetime.now(UTC) + timedelta(seconds=self._disconnect_timeout)).isoformat()
        timer_entry = {
            "user_id": str(user.id),
            "login": user.login,
            "side": side,
            "deadline_at": deadline_at,
            "timeout_seconds": self._disconnect_timeout,
        }

        try:
            await self._redis.hset(
                self._disconnects_key(lobby_id),
                str(user.id),
                json.dumps(timer_entry, ensure_ascii=False),
            )
            await self._redis.expire(self._disconnects_key(lobby_id), self._disconnect_timeout + 60)
            timers = await self.get_disconnect_timers(lobby_id=lobby_id)
        except RedisError:
            timers = [timer_entry]

        if lobby.status is ELobbyStatus.ACTIVE:
            await self._events_broker.publish(
                lobby_id=lobby_id,
                event=ELobbyEventType.PLAYER_DISCONNECTED,
                data={
                    "lobby": lobby.model_dump(mode="json"),
                    **timer_entry,
                    "disconnect_timers": timers,
                },
            )

        self._spawn(
            self._wait_and_enforce_timeout(
                lobby_id=lobby_id,
                user=user,
                expected_deadline=deadline_at,
            )
        )

    async def _wait_and_enforce_timeout(
        self,
        *,
        lobby_id: UUID,
        user: UserResponseSchema,
        expected_deadline: str,
    ) -> None:
        try:
            await asyncio.sleep(self._disconnect_timeout)
        except asyncio.CancelledError:
            return

        if self._closed:
            return

        # Если игрок успел вернуться на любую реплику — ничего не закрываем
        if await self.has_active_connection(lobby_id=lobby_id, user_id=user.id):
            return

        # Проверяем, что таймер не был отменён или перезаписан более свежим отключением
        try:
            raw_entry = await self._redis.hget(self._disconnects_key(lobby_id), str(user.id))
            if not raw_entry:
                return
            entry = json.loads(raw_entry)
            if entry.get("deadline_at") != expected_deadline:
                return
        except (RedisError, ValueError, TypeError):
            return

        # Распределённая блокировка в Redis, чтобы при одновременном выходе обоих игроков закрытие выполнилось один раз
        try:
            lock_acquired = await self._redis.set(
                self._close_lock_key(lobby_id),
                uuid4().hex,
                nx=True,
                ex=CLOSE_LOCK_TTL_SECONDS,
            )
            if not lock_acquired:
                return
        except RedisError:
            return

        try:
            game_service = self._build_background_game_service()
            lobby = await game_service.get_lobby(lobby_id=lobby_id)
            if lobby.status is ELobbyStatus.FINISHED:
                await self.clear_lobby_presence(lobby_id=lobby_id)
                return

            if lobby.status is ELobbyStatus.ACTIVE:
                await game_service.close_abandoned_lobby(
                    lobby_id=lobby_id,
                    reason="player_disconnect_timeout",
                    message=(
                        f"Лобби закрыто: игрок @{user.login} не вернулся "
                        f"в течение {self._disconnect_timeout} сек."
                    ),
                )
            elif lobby.status is ELobbyStatus.WAITING:
                await game_service.handle_waiting_player_timeout(
                    lobby_id=lobby_id,
                    user_id=user.id,
                    login=user.login,
                )
        except ObjectNotFoundException:
            await self.clear_lobby_presence(lobby_id=lobby_id)
        except Exception as err:
            logger.exception("Ошибка при автозакрытии лобби %s по таймауту: %s", lobby_id, err)
        finally:
            with suppress(RedisError):
                await self._redis.hdel(self._disconnects_key(lobby_id), str(user.id))
                await self._redis.delete(self._close_lock_key(lobby_id))
