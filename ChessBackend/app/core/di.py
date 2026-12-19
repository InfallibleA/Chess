from collections.abc import AsyncIterator

from dishka import Provider, Scope, make_async_container, provide
from dishka.integrations.fastapi import FastapiProvider
from fastapi import Request
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncEngine

from app.auth.provider import AuthProvider
from app.auth.service.auth import AuthService
from app.auth.session_store import SessionStore
from app.config import Settings, settings
from app.core.context import Context
from app.core.engines.database import Transaction
from app.game.provider import GameProvider
from app.users.repository.users import UsersRepository
from app.users.service.users import UsersService


class AppProvider(Provider):
    scope = Scope.APP

    @provide(scope=Scope.APP)
    def get_settings(self) -> Settings:
        return settings

    @provide(scope=Scope.APP)
    async def get_engine(self) -> AsyncIterator[AsyncEngine]:
        engine = Transaction().engine
        try:
            yield engine
        finally:
            await engine.dispose()

    @provide(scope=Scope.APP)
    async def get_redis(self, config: Settings) -> AsyncIterator[Redis]:
        client = Redis.from_url(config.redis_url, decode_responses=True)
        try:
            yield client
        finally:
            await client.aclose()

    @provide(scope=Scope.APP)
    def get_session_store(self, redis_client: Redis, config: Settings) -> SessionStore:
        ttl_seconds = min(
            config.SESSION_TTL_MINUTES * 60,
            config.JWT_ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        )
        return SessionStore(redis_client=redis_client, ttl_seconds=ttl_seconds)


class RequestProvider(Provider):
    scope = Scope.REQUEST

    @provide
    def get_transaction(self, engine: AsyncEngine) -> Transaction:
        # Пул соединений общий, состояние транзакции принадлежит одному HTTP-запросу.
        return Transaction(engine=engine)

    @provide
    def get_context(self, request: Request) -> Context:
        return Context(request=request)

    @provide
    def get_users_repository(self, transaction: Transaction, context: Context) -> UsersRepository:
        return UsersRepository(transaction=transaction, context=context)

    @provide
    def get_users_service(self, users_repository: UsersRepository) -> UsersService:
        return UsersService(users_repository=users_repository)

    @provide
    def get_auth_service(
        self,
        users_service: UsersService,
        config: Settings,
        session_store: SessionStore,
    ) -> AuthService:
        return AuthService(users_service=users_service, config=config, session_store=session_store)


def build_dishka_container():
    return make_async_container(
        AppProvider(),
        RequestProvider(),
        AuthProvider(),
        GameProvider(),
        FastapiProvider(),
    )
