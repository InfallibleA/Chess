from datetime import datetime
from uuid import UUID

from pydantic import Field, computed_field

from app.core.schemes.base import AppBaseModel
from app.game.enums import EChessColor, ELobbyStatus


class LobbyParticipantSchema(AppBaseModel):
    """Пользователь, находящийся в лобби (например, в зоне ожидания без стороны)."""

    id: UUID
    login: str


class LobbyParticipantCreateInternalSchema(AppBaseModel):
    """Внутренняя схема добавления участника в лобби."""

    lobby_id: UUID
    user_id: UUID


class LobbyCreateInternalSchema(AppBaseModel):
    """Внутренняя схема создания лобби для сохранения в БД."""

    player_white_id: UUID | None = None
    player_black_id: UUID | None = None
    fen: str


class LobbyJoinSchema(AppBaseModel):
    """Параметры присоединения к лобби (сторона опциональна; `null` — войти в зону ожидания)."""

    side: EChessColor | None = None
    """Сторона (`white` / `black`) или `null`, чтобы войти в зону ожидания без выбора стороны."""


class LobbySideSelectSchema(AppBaseModel):
    """Запрос на выбор или смену стороны в лобби."""

    side: EChessColor | None = None
    """`white` — белые, `black` — чёрные, `null` — вернуться в зону ожидания."""


class LobbyReadySchema(AppBaseModel):
    """Запрос на переключение готовности игрока в лобби."""

    ready: bool = True
    """`true` — готов к старту партии, `false` — снять готовность."""


class LobbyResponseSchema(AppBaseModel):
    """Состояние шахматного лобби."""

    id: UUID
    creator_id: UUID
    creator_login: str | None = None
    status: ELobbyStatus
    player_white_id: UUID | None = None
    player_white_login: str | None = None
    white_ready: bool = False
    player_black_id: UUID | None = None
    player_black_login: str | None = None
    black_ready: bool = False
    waiting_players: list[LobbyParticipantSchema] = Field(default_factory=list)
    """Участники лобби в зоне ожидания (не выбравшие белую или чёрную сторону)."""
    fen: str
    turn: EChessColor
    result: str | None = None
    created_at: datetime
    updated_at: datetime

    @computed_field
    @property
    def winner_side(self) -> EChessColor | None:
        """Победившая сторона (`white` или `black`), либо `None` при ничьей / незавершённой партии."""
        if self.result == "1-0":
            return EChessColor.WHITE
        if self.result == "0-1":
            return EChessColor.BLACK
        return None

    @computed_field
    @property
    def winner_id(self) -> UUID | None:
        """ID победителя, либо `None` при ничьей / незавершённой партии."""
        if self.winner_side is EChessColor.WHITE:
            return self.player_white_id
        if self.winner_side is EChessColor.BLACK:
            return self.player_black_id
        return None

    @computed_field
    @property
    def winner_login(self) -> str | None:
        """Логин победителя, либо `None` при ничьей / незавершённой партии."""
        if self.winner_side is EChessColor.WHITE:
            return self.player_white_login
        if self.winner_side is EChessColor.BLACK:
            return self.player_black_login
        return None
