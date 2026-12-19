from datetime import UTC, datetime, timedelta
from functools import lru_cache
from typing import Any
from uuid import UUID, uuid4

import bcrypt
import jwt
from google.auth.exceptions import GoogleAuthError
from google.auth.transport import requests as google_requests
from google.oauth2 import id_token as google_id_token

from app.config import Settings
from app.core.exceptions import UnauthorizedException

# Ограничение алгоритма bcrypt: всё, что длиннее, обрезается
BCRYPT_MAX_BYTES = 72
GOOGLE_ISSUERS = {"accounts.google.com", "https://accounts.google.com"}


def hash_password(password: str) -> str:
    """Возвращает bcrypt-хеш пароля."""
    return bcrypt.hashpw(_as_bytes(password), bcrypt.gensalt()).decode()


def verify_password(*, password: str, password_hash: str) -> bool:
    """Проверяет пароль по bcrypt-хешу."""
    try:
        return bcrypt.checkpw(_as_bytes(password), password_hash.encode())
    except ValueError:
        return False


@lru_cache
def get_dummy_password_hash() -> str:
    """Хеш-заглушка для выравнивания времени ответа, когда логин не найден."""
    return hash_password("dummy-password")


@lru_cache
def _get_google_request() -> google_requests.Request:
    """Кешированный HTTP-клиент google-auth для повторного использования публичных ключей Google."""
    return google_requests.Request()


def verify_google_id_token(*, token: str, client_id: str) -> dict[str, Any]:
    """Проверяет подпись, audience, issuer и срок действия Google ID Token."""
    try:
        payload = google_id_token.verify_oauth2_token(
            token,
            _get_google_request(),
            audience=client_id,
        )
    except (ValueError, GoogleAuthError) as err:
        raise UnauthorizedException(detail="Некорректный или истёкший Google ID Token.") from err

    if payload.get("iss") not in GOOGLE_ISSUERS:
        raise UnauthorizedException(detail="Недопустимый издатель Google-токена.")
    if not payload.get("sub"):
        raise UnauthorizedException(detail="Google-токен не содержит идентификатор пользователя.")
    if payload.get("email") and not payload.get("email_verified", False):
        raise UnauthorizedException(detail="Email в Google-аккаунте не подтверждён.")

    return payload


def create_access_token(*, user_id: UUID, config: Settings) -> tuple[str, int, str]:
    """Создаёт JWT access-токен с уникальным `jti`. Возвращает токен, TTL (сек) и `jti`."""
    expires_in = config.JWT_ACCESS_TOKEN_EXPIRE_MINUTES * 60
    jti = uuid4().hex
    now = datetime.now(UTC)
    payload = {
        "sub": str(user_id),
        "jti": jti,
        "iat": now,
        "exp": now + timedelta(seconds=expires_in),
    }
    token = jwt.encode(payload, config.JWT_SECRET_KEY, algorithm=config.JWT_ALGORITHM)
    return token, expires_in, jti


def decode_access_token(*, token: str, config: Settings) -> dict[str, Any]:
    """Декодирует access-токен, бросая UnauthorizedException при любой ошибке."""
    try:
        return jwt.decode(token, config.JWT_SECRET_KEY, algorithms=[config.JWT_ALGORITHM])
    except jwt.InvalidTokenError as err:
        raise UnauthorizedException(detail="Некорректный или истёкший токен.") from err


def _as_bytes(password: str) -> bytes:
    return password.encode()[:BCRYPT_MAX_BYTES]
