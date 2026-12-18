import asyncio
from collections.abc import AsyncIterable
from typing import Annotated
from uuid import UUID

from dishka import FromDishka
from dishka.integrations.fastapi import inject
from fastapi import APIRouter, Depends, Path, Query, Request, status
from fastapi.sse import EventSourceResponse, ServerSentEvent

from app.auth.dependencies import bearer_scheme, extract_sse_token
from app.auth.service.auth import AuthService
from app.game.enums import ELobbyStatus
from app.game.events import ELobbyEventType, LobbyEventsBroker
from app.game.schema.lobby import (
    LobbyJoinSchema,
    LobbyReadySchema,
    LobbyResponseSchema,
    LobbySideSelectSchema,
)
from app.game.schema.move import MoveCreateSchema, MoveMakeResponseSchema, MoveResponseSchema
from app.game.service.game_service import GameService
from app.users.schema.users import UserResponseSchema

SSE_KEEPALIVE_SECONDS = 20.0
SSE_RETRY_MS = 3000

router = APIRouter(
    prefix="/lobbies",
    tags=["lobbies"],
    dependencies=[Depends(bearer_scheme)],
)

LobbyIdPath = Annotated[UUID, Path(description="Идентификатор лобби")]


@inject
async def preload_lobby_for_sse(
    lobby_id: LobbyIdPath,
    request: Request,
    auth_service: FromDishka[AuthService],
    game_service: FromDishka[GameService],
    token: Annotated[
        str | None,
        Query(description="JWT access-токен (альтернатива заголовку Authorization для EventSource)"),
    ] = None,
) -> LobbyResponseSchema:
    """Проверяет авторизацию и существование лобби до открытия SSE-потока."""
    access_token = extract_sse_token(request, query_token=token)
    await auth_service.authenticate(token=access_token)
    return await game_service.get_lobby(lobby_id=lobby_id)


PreloadedLobbyDep = Annotated[LobbyResponseSchema, Depends(preload_lobby_for_sse)]


@router.post(
    "",
    status_code=status.HTTP_201_CREATED,
    summary="Создать шахматное лобби (белые и чёрные свободны, создатель в зоне ожидания)",
)
@inject
async def create_lobby(
    user: FromDishka[UserResponseSchema],
    game_service: FromDishka[GameService],
) -> LobbyResponseSchema:
    return await game_service.create_lobby(user=user)


@router.get(
    "",
    summary="Список лобби со статусом waiting для присоединения",
)
@inject
async def get_waiting_lobbies(
    user: FromDishka[UserResponseSchema],
    game_service: FromDishka[GameService],
) -> list[LobbyResponseSchema]:
    return await game_service.get_waiting_lobbies()


@router.get(
    "/my",
    summary="Список партий текущего пользователя (с фильтром по статусу)",
)
@inject
async def get_my_lobbies(
    user: FromDishka[UserResponseSchema],
    game_service: FromDishka[GameService],
    lobby_status: Annotated[
        ELobbyStatus | None,
        Query(alias="status", description="Фильтр по статусу партии (waiting, active, finished)"),
    ] = None,
) -> list[LobbyResponseSchema]:
    return await game_service.get_my_lobbies(user=user, status=lobby_status)


@router.get(
    "/{lobby_id}",
    summary="Состояние шахматного лобби",
)
@inject
async def get_lobby(
    lobby_id: LobbyIdPath,
    user: FromDishka[UserResponseSchema],
    game_service: FromDishka[GameService],
) -> LobbyResponseSchema:
    return await game_service.get_lobby(lobby_id=lobby_id)


@router.get(
    "/{lobby_id}/events",
    response_class=EventSourceResponse,
    summary="SSE-поток обновлений лобби и доски в реальном времени",
)
@inject
async def stream_lobby_events(
    request: Request,
    initial_lobby: PreloadedLobbyDep,
    events_broker: FromDishka[LobbyEventsBroker],
) -> AsyncIterable[ServerSentEvent]:
    """Отправляет `snapshot`, а затем события `player_joined`, `player_left`, `side_changed`, `ready_changed`, `game_started`, `move`, `resigned`."""
    async with events_broker.subscribe(initial_lobby.id) as queue:
        yield ServerSentEvent(
            data={"lobby": initial_lobby.model_dump(mode="json")},
            event=ELobbyEventType.SNAPSHOT.value,
            retry=SSE_RETRY_MS,
        )

        while True:
            try:
                event = await asyncio.wait_for(queue.get(), timeout=SSE_KEEPALIVE_SECONDS)
            except TimeoutError:
                if await request.is_disconnected():
                    break
                yield ServerSentEvent(comment="keepalive")
                continue

            yield ServerSentEvent(
                data=event.data,
                event=event.event.value,
                id=event.id,
            )


@router.post(
    "/{lobby_id}/join",
    summary="Войти в лобби (в зону ожидания или сразу на свободную сторону)",
)
@inject
async def join_lobby(
    lobby_id: LobbyIdPath,
    user: FromDishka[UserResponseSchema],
    game_service: FromDishka[GameService],
    data: LobbyJoinSchema | None = None,
) -> LobbyResponseSchema:
    return await game_service.join_lobby(lobby_id=lobby_id, user=user, data=data or LobbyJoinSchema())


@router.post(
    "/{lobby_id}/side",
    summary="Выбрать или сменить сторону (white, black или null — в зону ожидания)",
)
@inject
async def select_side(
    lobby_id: LobbyIdPath,
    data: LobbySideSelectSchema,
    user: FromDishka[UserResponseSchema],
    game_service: FromDishka[GameService],
) -> LobbyResponseSchema:
    return await game_service.select_side(lobby_id=lobby_id, user=user, data=data)


@router.post(
    "/{lobby_id}/ready",
    summary="Подтвердить или снять готовность (когда готовы обе стороны — партия начинается)",
)
@inject
async def set_ready(
    lobby_id: LobbyIdPath,
    user: FromDishka[UserResponseSchema],
    game_service: FromDishka[GameService],
    data: LobbyReadySchema | None = None,
) -> LobbyResponseSchema:
    return await game_service.set_ready(lobby_id=lobby_id, user=user, data=data or LobbyReadySchema())


@router.post(
    "/{lobby_id}/leave",
    summary="Покинуть лобби (в статусе waiting освобождает занятую сторону)",
)
@inject
async def leave_lobby(
    lobby_id: LobbyIdPath,
    user: FromDishka[UserResponseSchema],
    game_service: FromDishka[GameService],
) -> LobbyResponseSchema:
    return await game_service.leave_lobby(lobby_id=lobby_id, user=user)


@router.post(
    "/{lobby_id}/resign",
    summary="Сдаться в текущей партии",
)
@inject
async def resign(
    lobby_id: LobbyIdPath,
    user: FromDishka[UserResponseSchema],
    game_service: FromDishka[GameService],
) -> LobbyResponseSchema:
    return await game_service.resign(lobby_id=lobby_id, user=user)


@router.post(
    "/{lobby_id}/moves",
    status_code=status.HTTP_201_CREATED,
    summary="Совершить ход в партии",
)
@inject
async def make_move(
    lobby_id: LobbyIdPath,
    data: MoveCreateSchema,
    user: FromDishka[UserResponseSchema],
    game_service: FromDishka[GameService],
) -> MoveMakeResponseSchema:
    return await game_service.make_move(lobby_id=lobby_id, user=user, data=data)


@router.get(
    "/{lobby_id}/moves",
    summary="История ходов в лобби",
)
@inject
async def get_moves(
    lobby_id: LobbyIdPath,
    user: FromDishka[UserResponseSchema],
    game_service: FromDishka[GameService],
) -> list[MoveResponseSchema]:
    return await game_service.get_moves(lobby_id=lobby_id)
