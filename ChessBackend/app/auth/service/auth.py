import asyncio
import re
import secrets
from uuid import UUID

from app.auth.schema.auth import (
    AuthProvidersResponseSchema,
    GoogleLoginSchema,
    LoginSchema,
    TokenResponseSchema,
)
from app.auth.security import (
    create_access_token,
    decode_access_token,
    get_dummy_password_hash,
    hash_password,
    verify_google_id_token,
    verify_password,
)
from app.auth.session_store import SessionStore
from app.config import Settings
from app.core.exceptions import (
    ConflictException,
    ForbiddenException,
    ObjectNotFoundException,
    UnauthorizedException,
    UniqueConstraintException,
    ValidationException,
)
from app.users.schema.users import UserCreateSchema, UserResponseSchema
from app.users.service.users import UsersService

_LOGIN_SANITIZE_RE = re.compile(r"[^a-zA-Z0-9_.-]+")


class AuthService:
    """Сервис регистрации, аутентификации и выдачи JWT (одно активное устройство)."""

    def __init__(
        self,
        *,
        users_service: UsersService,
        config: Settings,
        session_store: SessionStore | None = None,
    ) -> None:
        self._users_service = users_service
        self._config = config
        self._session_store = session_store

    def get_providers(self) -> AuthProvidersResponseSchema:
        """Возвращает публичные настройки доступных провайдеров входа."""
        client_id = self._config.GOOGLE_CLIENT_ID
        return AuthProvidersResponseSchema(
            google_enabled=bool(client_id),
            google_client_id=client_id,
        )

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
        """Проверяет учётные данные и выдаёт JWT (блокирует повторный вход с другого устройства)."""
        credentials = await self._users_service.get_credentials(login=data.login)
        has_password = credentials is not None and credentials.password_hash is not None
        password_hash = (
            credentials.password_hash
            if has_password and credentials is not None and credentials.password_hash is not None
            else await asyncio.to_thread(get_dummy_password_hash)
        )

        is_valid = await asyncio.to_thread(verify_password, password=data.password, password_hash=password_hash)
        if not is_valid or not has_password or credentials is None:
            raise UnauthorizedException(detail="Неверный логин или пароль.")
        if credentials.is_blocked:
            raise ForbiddenException(detail="Пользователь заблокирован.")

        return await self._issue_session_token(user_id=credentials.id)

    async def login_with_google(self, *, data: GoogleLoginSchema) -> TokenResponseSchema:
        """Проверяет Google ID Token, находит/создаёт пользователя и выдаёт JWT."""
        client_id = self._config.GOOGLE_CLIENT_ID
        if not client_id:
            raise ValidationException(detail="Авторизация через Google не настроена на сервере.")

        payload = await asyncio.to_thread(
            verify_google_id_token,
            token=data.id_token,
            client_id=client_id,
        )
        google_sub = str(payload["sub"])
        raw_email = payload.get("email")
        email = str(raw_email).strip().lower() if isinstance(raw_email, str) and raw_email.strip() else None
        display_name = str(payload.get("name") or "").strip()

        existing = await self._users_service.get_by_google_sub(google_sub=google_sub)
        if existing is not None:
            if existing.is_blocked:
                raise ForbiddenException(detail="Пользователь заблокирован.")
            return await self._issue_session_token(user_id=existing.id)

        if email is not None:
            by_email = await self._users_service.get_by_email(email=email)
            if by_email is not None:
                if by_email.is_blocked:
                    raise ForbiddenException(detail="Пользователь заблокирован.")
                await self._users_service.link_google(pk=by_email.id, google_sub=google_sub, email=email)
                return await self._issue_session_token(user_id=by_email.id)

        login = await self._generate_unique_login(email=email, display_name=display_name)
        created = await self._users_service.create_google_client(
            login=login,
            google_sub=google_sub,
            email=email,
        )
        return await self._issue_session_token(user_id=created.id)

    async def authenticate(self, *, token: str) -> UserResponseSchema:
        """Возвращает пользователя по access-токену и продлевает активную сессию в Redis."""
        user_id, jti = self._parse_token_claims(token=token)

        if self._session_store is not None:
            is_active = await self._session_store.validate_and_touch(user_id=user_id, jti=jti)
            if not is_active:
                raise UnauthorizedException(detail="Сессия завершена или недействительна. Выполните вход заново.")

        try:
            user = await self._users_service.get_one(pk=user_id)
        except ObjectNotFoundException as err:
            raise UnauthorizedException(detail="Пользователь не найден.") from err

        if user.is_blocked:
            if self._session_store is not None:
                await self._session_store.release(user_id=user_id)
            raise ForbiddenException(detail="Пользователь заблокирован.")
        return user

    async def touch_session(self, *, token: str) -> bool:
        """Продлевает TTL текущей сессии (используется в keepalive SSE-соединений)."""
        if self._session_store is None:
            return True
        user_id, jti = self._parse_token_claims(token=token)
        return await self._session_store.validate_and_touch(user_id=user_id, jti=jti)

    async def logout(self, *, token: str) -> None:
        """Завершает текущую активную сессию в Redis, освобождая вход с других устройств."""
        if self._session_store is None:
            return
        user_id, jti = self._parse_token_claims(token=token)
        await self._session_store.release(user_id=user_id, jti=jti)

    async def revoke_user_session(self, *, user_id: UUID) -> None:
        """Принудительно завершает сессию пользователя (например, при блокировке)."""
        if self._session_store is not None:
            await self._session_store.release(user_id=user_id)

    def _parse_token_claims(self, *, token: str) -> tuple[UUID, str]:
        payload = decode_access_token(token=token, config=self._config)
        try:
            user_id = UUID(payload["sub"])
            jti = str(payload["jti"])
            if not jti:
                raise ValueError("empty jti")
        except (KeyError, TypeError, ValueError) as err:
            raise UnauthorizedException(detail="Некорректный токен.") from err
        return user_id, jti

    async def _generate_unique_login(self, *, email: str | None, display_name: str) -> str:
        """Формирует уникальный читаемый логин из email или имени Google-профиля."""
        raw_base = email.split("@", 1)[0] if email and "@" in email else display_name
        cleaned = _LOGIN_SANITIZE_RE.sub("_", raw_base).strip("._-")[:32]
        base = cleaned if len(cleaned) >= 3 else "player"

        if not await self._users_service.has_login(login=base):
            return base

        for _ in range(10):
            candidate = f"{base}_{secrets.token_hex(2)}"
            if not await self._users_service.has_login(login=candidate):
                return candidate

        return f"player_{secrets.token_hex(4)}"

    async def _issue_session_token(self, *, user_id: UUID) -> TokenResponseSchema:
        token, expires_in, jti = create_access_token(user_id=user_id, config=self._config)
        if self._session_store is not None:
            acquired = await self._session_store.acquire(user_id=user_id, jti=jti)
            if not acquired:
                raise ConflictException(detail="Сессия уже активна на другом устройстве.")
        return TokenResponseSchema(access_token=token, expires_in=expires_in)
