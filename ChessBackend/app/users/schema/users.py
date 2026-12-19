from datetime import datetime
from uuid import UUID

from pydantic import Field

from app.core.enums import EUserRole
from app.core.exceptions import ForbiddenException
from app.core.schemes.base import AppBaseModel


class UserCreateSchema(AppBaseModel):
    """Данные для создания пользователя (CLI и саморегистрация)."""

    login: str = Field(min_length=3, max_length=255)
    password: str = Field(min_length=8, max_length=128)


class UserCreateInternalSchema(AppBaseModel):
    """Данные для создания пользователя внутри приложения (пароль уже захеширован или отсутствует для OAuth)."""

    login: str
    password_hash: str | None = None
    google_sub: str | None = None
    email: str | None = None
    role: EUserRole = EUserRole.CLIENT


class UserCredentialsSchema(AppBaseModel):
    """Учётные данные пользователя. Наружу не отдаётся."""

    id: UUID
    login: str
    password_hash: str | None = None
    google_sub: str | None = None
    email: str | None = None
    is_blocked: bool = False


class UserFilterSchema(AppBaseModel):
    """Фильтры списка пользователей."""

    login: str | None = Field(default=None, max_length=255)
    """Поиск по логину: вхождение подстроки без учёта регистра."""

    role: EUserRole | None = None


class UserResponseSchema(AppBaseModel):
    """Публичное представление пользователя."""

    id: UUID
    login: str
    email: str | None = None
    role: EUserRole
    is_blocked: bool = False
    """Заблокированный пользователь не может войти и пользоваться API."""
    is_lobby_created: bool = False
    """Флаг наличия у пользователя созданного активного/ожидающего лобби."""
    created_at: datetime


class AdminUserSchema(UserResponseSchema):
    """Текущий пользователь, проверенный на роль администратора."""

    @classmethod
    def from_user(cls, user: UserResponseSchema) -> "AdminUserSchema":
        """Возвращает пользователя как администратора или бросает ForbiddenException."""
        if user.role is not EUserRole.ADMIN:
            raise ForbiddenException(detail="Действие доступно только администратору.")
        return cls.model_validate(user, from_attributes=True)
