from app.core.schemes.base import AppBaseModel


class LoginSchema(AppBaseModel):
    """Учётные данные для входа."""

    login: str
    password: str


class TokenResponseSchema(AppBaseModel):
    """Выданный access-токен."""

    access_token: str
    token_type: str = "Bearer"
    expires_in: int
