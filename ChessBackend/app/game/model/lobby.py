from uuid import UUID

from sqlalchemy import Boolean, ForeignKey, String, text
from sqlalchemy import Enum as SAEnum
from sqlalchemy.orm import Mapped, mapped_column

from app.core.models.base import Base
from app.game.enums import STARTING_FEN, EChessColor, ELobbyStatus


class Lobby(Base):
    """Шахматное лобби / партия с текущей позицией в формате FEN и статусами готовности."""

    __tablename__ = "lobbies"

    creator_id: Mapped[UUID] = mapped_column(ForeignKey("users.id"), index=True, nullable=False)
    status: Mapped[ELobbyStatus] = mapped_column(
        SAEnum(ELobbyStatus, name="lobby_status", values_callable=lambda enum: [e.value for e in enum]),
        server_default=ELobbyStatus.WAITING.value,
        default=ELobbyStatus.WAITING,
        nullable=False,
    )
    player_white_id: Mapped[UUID | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    player_black_id: Mapped[UUID | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    white_ready: Mapped[bool] = mapped_column(Boolean, server_default=text("false"), default=False, nullable=False)
    black_ready: Mapped[bool] = mapped_column(Boolean, server_default=text("false"), default=False, nullable=False)
    fen: Mapped[str] = mapped_column(
        String(255),
        server_default=STARTING_FEN,
        default=STARTING_FEN,
        nullable=False,
    )
    turn: Mapped[EChessColor] = mapped_column(
        SAEnum(EChessColor, name="chess_color", values_callable=lambda enum: [e.value for e in enum]),
        server_default=EChessColor.WHITE.value,
        default=EChessColor.WHITE,
        nullable=False,
    )
    result: Mapped[str | None] = mapped_column(String(16), nullable=True)
