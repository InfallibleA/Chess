from pydantic import Field

from app.core.schemes.base import AppBaseModel


class LoginSchema(AppBaseModel):
    """Учётные данные для входа."""

    login: str
    password: str


class GoogleLoginSchema(AppBaseModel):
    """Google Identity Services ID Token для входа/регистрации через Google."""

    id_token: str = Field(min_length=10)


class AuthProvidersResponseSchema(AppBaseModel):
    """Доступные внешние провайдеры авторизации и их публичная конфигурация."""

    google_enabled: bool = False
    google_client_id: str | None = None


class TokenResponseSchema(AppBaseModel):
    """Выданный access-токен."""

    access_token: str
    token_type: str = "Bearer"
    expires_in: int
