from uuid import UUID

from sqlalchemy import ForeignKey, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.core.models.base import Base


class LobbyParticipant(Base):
    """Участник шахматного лобби (включая игроков в зоне ожидания без выбранной стороны)."""

    __tablename__ = "lobby_participants"
    __table_args__ = (UniqueConstraint("lobby_id", "user_id", name="uq_lobby_participants_lobby_user"),)

    lobby_id: Mapped[UUID] = mapped_column(
        ForeignKey("lobbies.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    user_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id"),
        index=True,
        nullable=False,
    )
