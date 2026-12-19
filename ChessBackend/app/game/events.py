"""Redis Pub/Sub брокер событий шахматных лобби для Server-Sent Events (SSE).

Поддерживает работу с любым количеством воркеров (`--workers N`) и реплик бекенда:
каждый воркер держит одно мультиплексированное Pub/Sub-соединение к Redis и
рассылает полученные события своим локальным SSE-подписчикам.
"""

import asyncio
import json
import logging
from collections import defaultdict
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager, suppress
from dataclasses import dataclass
from enum import StrEnum
from typing import Any
from uuid import UUID, uuid4

from redis.asyncio import Redis
from redis.asyncio.client import PubSub
from redis.exceptions import RedisError

logger = logging.getLogger(__name__)

CHANNEL_PREFIX = "chess:lobby:"
MAX_SUBSCRIBER_QUEUE_SIZE = 64
PUBSUB_POLL_TIMEOUT_SECONDS = 1.0
RECONNECT_DELAY_SECONDS = 1.0


class ELobbyEventType(StrEnum):
    """Типы SSE-событий шахматного лобби."""

    SNAPSHOT = "snapshot"
    PLAYER_JOINED = "player_joined"
    PLAYER_LEFT = "player_left"
    SIDE_CHANGED = "side_changed"
    READY_CHANGED = "ready_changed"
    GAME_STARTED = "game_started"
    MOVE = "move"
    RESIGNED = "resigned"
    PLAYER_DISCONNECTED = "player_disconnected"
    PLAYER_RECONNECTED = "player_reconnected"
    LOBBY_CLOSED = "lobby_closed"


@dataclass(frozen=True)
class LobbyEvent:
    """Событие обновления состояния лобби для отправки по SSE."""

    id: str
    event: ELobbyEventType
    data: dict[str, Any]


def _channel_name(lobby_id: UUID) -> str:
    return f"{CHANNEL_PREFIX}{lobby_id}"


def _parse_lobby_id(channel: str | bytes) -> UUID | None:
    channel_str = channel.decode("utf-8") if isinstance(channel, bytes) else channel
    if not channel_str.startswith(CHANNEL_PREFIX):
        return None
    try:
        return UUID(channel_str.removeprefix(CHANNEL_PREFIX))
    except ValueError:
        return None


class LobbyEventsBroker:
    """Брокер рассылки событий лобби через Redis Pub/Sub между всеми воркерами."""

    def __init__(self, *, redis_client: Redis) -> None:
        self._redis = redis_client
        self._pubsub: PubSub | None = None
        self._subscribers: dict[UUID, set[asyncio.Queue[LobbyEvent]]] = defaultdict(set)
        self._lock = asyncio.Lock()
        self._reader_task: asyncio.Task[None] | None = None
        self._closed = False

    async def ping(self) -> bool:
        """Проверяет доступность Redis (используется в readiness-пробе)."""
        return bool(await self._redis.ping())

    @asynccontextmanager
    async def subscribe(self, lobby_id: UUID) -> AsyncIterator[asyncio.Queue[LobbyEvent]]:
        """Подписывает локальную SSE-очередь на события указанного лобби."""
        queue: asyncio.Queue[LobbyEvent] = asyncio.Queue(maxsize=MAX_SUBSCRIBER_QUEUE_SIZE)
        channel = _channel_name(lobby_id)

        async with self._lock:
            is_first_subscriber = len(self._subscribers[lobby_id]) == 0
            self._subscribers[lobby_id].add(queue)
            if is_first_subscriber:
                if self._pubsub is None:
                    self._pubsub = self._redis.pubsub()
                await self._pubsub.subscribe(channel)
            if self._reader_task is None or self._reader_task.done():
                self._reader_task = asyncio.create_task(self._reader_loop())

        try:
            yield queue
        finally:
            async with self._lock:
                subscribers = self._subscribers.get(lobby_id)
                if subscribers is not None:
                    subscribers.discard(queue)
                    if not subscribers:
                        self._subscribers.pop(lobby_id, None)
                        if self._pubsub is not None:
                            with suppress(RedisError, OSError):
                                await self._pubsub.unsubscribe(channel)

    async def publish(self, *, lobby_id: UUID, event: ELobbyEventType, data: dict[str, Any]) -> None:
        """Публикует событие в Redis Pub/Sub для доставки на все воркеры."""
        payload = json.dumps(
            {
                "id": uuid4().hex,
                "event": event.value,
                "data": data,
            },
            ensure_ascii=False,
        )
        await self._redis.publish(_channel_name(lobby_id), payload)

    async def close(self) -> None:
        """Корректно останавливает фонового читателя и закрывает Pub/Sub-подписку."""
        self._closed = True
        if self._reader_task is not None and not self._reader_task.done():
            self._reader_task.cancel()
            with suppress(asyncio.CancelledError):
                await self._reader_task
        if self._pubsub is not None:
            with suppress(RedisError, OSError):
                await self._pubsub.aclose()
            self._pubsub = None

    async def _reader_loop(self) -> None:
        """Читает сообщения из общего Pub/Sub-соединения и раздаёт их локальным очередям."""
        while not self._closed:
            try:
                if self._pubsub is None or not self._subscribers:
                    await asyncio.sleep(0.1)
                    continue

                raw_message = await self._pubsub.get_message(
                    ignore_subscribe_messages=True,
                    timeout=PUBSUB_POLL_TIMEOUT_SECONDS,
                )
                if raw_message is None:
                    await asyncio.sleep(0.01)
                    continue
                if raw_message.get("type") != "message":
                    continue

                self._dispatch_raw_message(raw_message)
            except asyncio.CancelledError:
                raise
            except (RedisError, OSError) as err:
                logger.warning("Потеряно соединение Redis Pub/Sub, переподключение: %s", err)
                await asyncio.sleep(RECONNECT_DELAY_SECONDS)
                await self._reconnect_pubsub()

    async def _reconnect_pubsub(self) -> None:
        """Пересоздаёт Pub/Sub-соединение и восстанавливает активные подписки после обрыва."""
        if self._closed:
            return
        async with self._lock:
            if self._pubsub is not None:
                with suppress(RedisError, OSError):
                    await self._pubsub.aclose()
            self._pubsub = self._redis.pubsub()
            active_channels = [_channel_name(lobby_id) for lobby_id in self._subscribers]
            if active_channels:
                with suppress(RedisError, OSError):
                    await self._pubsub.subscribe(*active_channels)

    def _dispatch_raw_message(self, raw_message: dict[str, Any]) -> None:
        """Десериализует сообщение Redis и кладёт его в очереди подписчиков лобби."""
        lobby_id = _parse_lobby_id(raw_message["channel"])
        if lobby_id is None:
            return

        subscribers = self._subscribers.get(lobby_id)
        if not subscribers:
            return

        raw_data = raw_message["data"]
        if isinstance(raw_data, bytes):
            raw_data = raw_data.decode("utf-8")

        try:
            parsed = json.loads(raw_data)
            message = LobbyEvent(
                id=str(parsed["id"]),
                event=ELobbyEventType(parsed["event"]),
                data=parsed["data"],
            )
        except (KeyError, TypeError, ValueError) as err:
            logger.warning("Некорректный формат события Redis для лобби %s: %s", lobby_id, err)
            return

        for queue in list(subscribers):
            if queue.full():
                # Если клиент не успевает читать — сбрасываем самое старое событие,
                # чтобы доставить актуальное состояние доски.
                with suppress(asyncio.QueueEmpty):
                    queue.get_nowait()
            with suppress(asyncio.QueueFull):
                queue.put_nowait(message)
