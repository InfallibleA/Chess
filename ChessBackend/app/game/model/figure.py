from sqlalchemy import Enum as SAEnum
from sqlalchemy import String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.core.models.base import Base
from app.game.enums import EChessColor


class Figure(Base):
    """Справочник шахматных фигур (6 типов × 2 цвета = 12 записей)."""

    __tablename__ = "figures"
    __table_args__ = (UniqueConstraint("name", "color", name="uq_figures_name_color"),)

    name: Mapped[str] = mapped_column(String(32), nullable=False)
    color: Mapped[EChessColor] = mapped_column(
        SAEnum(EChessColor, name="chess_color", values_callable=lambda enum: [e.value for e in enum]),
        nullable=False,
    )
