from collections.abc import AsyncIterator

from dishka import Provider, Scope, provide
from redis.asyncio import Redis
from sqlalchemy.ext.asyncio import AsyncEngine

from app.config import Settings
from app.core.context import Context
from app.core.engines.database import Transaction
from app.game.chess_engine import ChessEngine
from app.game.events import LobbyEventsBroker
from app.game.presence import LobbyPresenceManager
from app.game.repository.figures import FiguresRepository
from app.game.repository.lobbies import LobbiesRepository
from app.game.repository.lobby_participants import LobbyParticipantsRepository
from app.game.repository.moves import MovesRepository
from app.game.service.game_service import GameService
from app.users.service.users import UsersService


class GameProvider(Provider):
    """DI-провайдер игровой части: движок, Redis Pub/Sub брокер, присутствие, репозитории и GameService."""

    @provide(scope=Scope.APP)
    def get_chess_engine(self) -> ChessEngine:
        return ChessEngine()

    @provide(scope=Scope.APP)
    async def get_events_broker(self, redis_client: Redis) -> AsyncIterator[LobbyEventsBroker]:
        broker = LobbyEventsBroker(redis_client=redis_client)
        try:
            yield broker
        finally:
            await broker.close()

    @provide(scope=Scope.APP)
    async def get_presence_manager(
        self,
        redis_client: Redis,
        events_broker: LobbyEventsBroker,
        engine: AsyncEngine,
        chess_engine: ChessEngine,
        config: Settings,
    ) -> AsyncIterator[LobbyPresenceManager]:
        manager = LobbyPresenceManager(
            redis_client=redis_client,
            events_broker=events_broker,
            engine=engine,
            chess_engine=chess_engine,
            disconnect_timeout_seconds=config.LOBBY_DISCONNECT_TIMEOUT_SECONDS,
        )
        try:
            yield manager
        finally:
            await manager.close()

    @provide(scope=Scope.REQUEST)
    def get_figures_repository(self, transaction: Transaction, context: Context) -> FiguresRepository:
        return FiguresRepository(transaction=transaction, context=context)

    @provide(scope=Scope.REQUEST)
    def get_lobbies_repository(self, transaction: Transaction, context: Context) -> LobbiesRepository:
        return LobbiesRepository(transaction=transaction, context=context)

    @provide(scope=Scope.REQUEST)
    def get_participants_repository(self, transaction: Transaction, context: Context) -> LobbyParticipantsRepository:
        return LobbyParticipantsRepository(transaction=transaction, context=context)

    @provide(scope=Scope.REQUEST)
    def get_moves_repository(self, transaction: Transaction, context: Context) -> MovesRepository:
        return MovesRepository(transaction=transaction, context=context)

    @provide(scope=Scope.REQUEST)
    def get_game_service(
        self,
        transaction: Transaction,
        lobbies_repository: LobbiesRepository,
        participants_repository: LobbyParticipantsRepository,
        moves_repository: MovesRepository,
        figures_repository: FiguresRepository,
        users_service: UsersService,
        chess_engine: ChessEngine,
        events_broker: LobbyEventsBroker,
        presence_manager: LobbyPresenceManager,
    ) -> GameService:
        return GameService(
            transaction=transaction,
            lobbies_repository=lobbies_repository,
            participants_repository=participants_repository,
            moves_repository=moves_repository,
            figures_repository=figures_repository,
            users_service=users_service,
            chess_engine=chess_engine,
            events_broker=events_broker,
            presence_manager=presence_manager,
        )
