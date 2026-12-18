from uuid import UUID

from sqlalchemy import Boolean, ForeignKey, String, text
from sqlalchemy import Enum as SAEnum
from sqlalchemy.orm import Mapped, mapped_column

from app.core.models.base import Base
from app.game.enums import EMoveType


class Move(Base):
    """Запись о совершённом ходе в партии."""

    __tablename__ = "moves"

    lobby_id: Mapped[UUID] = mapped_column(
        ForeignKey("lobbies.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id"), nullable=False)
    figure_id: Mapped[UUID] = mapped_column(ForeignKey("figures.id"), nullable=False)
    from_square: Mapped[str] = mapped_column(String(2), nullable=False)
    to_square: Mapped[str] = mapped_column(String(2), nullable=False)
    move_type: Mapped[EMoveType] = mapped_column(
        SAEnum(EMoveType, name="move_type", values_callable=lambda enum: [e.value for e in enum]),
        nullable=False,
    )
    promotion_piece: Mapped[str | None] = mapped_column(String(16), nullable=True)
    fen_before: Mapped[str] = mapped_column(String(255), nullable=False)
    fen_after: Mapped[str] = mapped_column(String(255), nullable=False)
    is_check: Mapped[bool] = mapped_column(Boolean, server_default=text("false"), default=False, nullable=False)
    is_checkmate: Mapped[bool] = mapped_column(Boolean, server_default=text("false"), default=False, nullable=False)
