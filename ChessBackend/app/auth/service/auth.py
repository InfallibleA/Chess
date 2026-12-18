import asyncio
from uuid import UUID

from app.auth.schema.auth import LoginSchema, TokenResponseSchema
from app.auth.security import (
    create_access_token,
    decode_access_token,
    get_dummy_password_hash,
    hash_password,
    verify_password,
)
from app.config import Settings
from app.core.exceptions import (
    ForbiddenException,
    ObjectNotFoundException,
    UnauthorizedException,
    UniqueConstraintException,
)
from app.users.schema.users import UserCreateSchema, UserResponseSchema
from app.users.service.users import UsersService


class AuthService:
    """Сервис регистрации, аутентификации и выдачи JWT."""

    def __init__(
        self,
        *,
        users_service: UsersService,
        config: Settings,
    ) -> None:
        self._users_service = users_service
        self._config = config

    async def create_admin(self, *, data: UserCreateSchema) -> UserResponseSchema:
        """Создаёт администратора от лица ROOT_USER (используется CLI)."""
        if await self._users_service.has_login(login=data.login):
            raise UniqueConstraintException(fields=["login"])

        password_hash = await asyncio.to_thread(hash_password, data.password)
        return await self._users_service.create_admin(login=data.login, password_hash=password_hash)

    async def register(self, *, data: UserCreateSchema) -> UserResponseSchema:
        """Открытая саморегистрация: создаёт пользователя с ролью client."""
        if await self._users_service.has_login(login=data.login):
            raise UniqueConstraintException(fields=["login"])

        password_hash = await asyncio.to_thread(hash_password, data.password)
        return await self._users_service.create_client(login=data.login, password_hash=password_hash)

    async def login(self, *, data: LoginSchema) -> TokenResponseSchema:
        """Проверяет учётные данные и выдаёт JWT."""
        credentials = await self._users_service.get_credentials(login=data.login)
        password_hash = credentials.password_hash if credentials else await asyncio.to_thread(get_dummy_password_hash)

        is_valid = await asyncio.to_thread(verify_password, password=data.password, password_hash=password_hash)
        if not is_valid or credentials is None:
            raise UnauthorizedException(detail="Неверный логин или пароль.")
        if credentials.is_blocked:
            raise ForbiddenException(detail="Пользователь заблокирован.")

        return self._issue_token(user_id=credentials.id)

    async def authenticate(self, *, token: str) -> UserResponseSchema:
        """Возвращает пользователя по access-токену."""
        payload = decode_access_token(token=token, config=self._config)
        try:
            user_id = UUID(payload["sub"])
        except (KeyError, TypeError, ValueError) as err:
            raise UnauthorizedException(detail="Некорректный токен.") from err

        try:
            user = await self._users_service.get_one(pk=user_id)
        except ObjectNotFoundException as err:
            raise UnauthorizedException(detail="Пользователь не найден.") from err

        if user.is_blocked:
            raise ForbiddenException(detail="Пользователь заблокирован.")
        return user

    def _issue_token(self, *, user_id: UUID) -> TokenResponseSchema:
        token, expires_in = create_access_token(user_id=user_id, config=self._config)
        return TokenResponseSchema(access_token=token, expires_in=expires_in)
