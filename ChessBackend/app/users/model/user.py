from sqlalchemy import Boolean, String, text
from sqlalchemy import Enum as SAEnum
from sqlalchemy.orm import Mapped, mapped_column

from app.core.enums import EUserRole
from app.core.models.base import Base
from app.core.models.soft_del_mixin import SoftDelMixin


class User(SoftDelMixin, Base):
    __tablename__ = "users"

    login: Mapped[str] = mapped_column(String(255), unique=True)
    password_hash: Mapped[str | None] = mapped_column(String(255), nullable=True)
    google_sub: Mapped[str | None] = mapped_column(String(255), unique=True, nullable=True)
    email: Mapped[str | None] = mapped_column(String(320), unique=True, nullable=True)
    role: Mapped[EUserRole] = mapped_column(
        SAEnum(EUserRole, name="user_role", values_callable=lambda enum: [e.value for e in enum]),
        server_default=EUserRole.CLIENT.value,
    )
    # Заблокированный пользователь не может войти и пользоваться API
    is_blocked: Mapped[bool] = mapped_column(Boolean, server_default=text("false"), default=False)
    # Есть ли у пользователя активное/ожидающее созданное им лобби
    is_lobby_created: Mapped[bool] = mapped_column(Boolean, server_default=text("false"), default=False, nullable=False)
