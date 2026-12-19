"""Redis-хранилище единственной активной сессии пользователя (одно устройство одновременно)."""

from uuid import UUID

from redis.asyncio import Redis

SESSION_KEY_PREFIX = "chess:session:"

_RELEASE_IF_MATCH_LUA = """
if redis.call("GET", KEYS[1]) == ARGV[1] then
    return redis.call("DEL", KEYS[1])
else
    return 0
end
"""


class SessionStore:
    """Хранит текущий `jti` активной сессии пользователя в Redis со скользящим TTL."""

    def __init__(self, *, redis_client: Redis, ttl_seconds: int) -> None:
        self._redis = redis_client
        self._ttl_seconds = max(60, ttl_seconds)

    @staticmethod
    def _key(user_id: UUID) -> str:
        return f"{SESSION_KEY_PREFIX}{user_id}"

    async def acquire(self, *, user_id: UUID, jti: str) -> bool:
        """Атомарно занимает слот сессии (SET NX EX). Возвращает False, если сессия уже активна."""
        acquired = await self._redis.set(
            self._key(user_id),
            jti,
            nx=True,
            ex=self._ttl_seconds,
        )
        return bool(acquired)

    async def validate_and_touch(self, *, user_id: UUID, jti: str) -> bool:
        """Проверяет, что `jti` совпадает с активной сессией, и продлевает её скользящий TTL."""
        key = self._key(user_id)
        current = await self._redis.get(key)
        if current != jti:
            return False
        await self._redis.expire(key, self._ttl_seconds)
        return True

    async def release(self, *, user_id: UUID, jti: str | None = None) -> None:
        """Завершает сессию пользователя (если передан `jti` — удаляет только при совпадении)."""
        key = self._key(user_id)
        if jti is None:
            await self._redis.delete(key)
            return
        await self._redis.eval(_RELEASE_IF_MATCH_LUA, 1, key, jti)
