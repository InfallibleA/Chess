from functools import lru_cache
from ipaddress import IPv4Address
from typing import Annotated

from pydantic import AnyUrl, PostgresDsn, field_validator, model_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

from app.definitions import ENV_FILE


class Settings(BaseSettings):
    """Конфигурация приложения, загружаемая из переменных окружения и `.env`."""

    # База данных PostgreSQL
    DB_SCHEME: str = "postgresql+asyncpg"
    POSTGRES_HOST: str = "localhost"
    POSTGRES_PORT: int = 5432
    POSTGRES_DB: str
    POSTGRES_USER: str
    POSTGRES_PASSWORD: str
    DB_POOL_SIZE: int = 5
    DB_MAX_OVERFLOW: int = 10

    # Redis (Pub/Sub для реалтайм-событий SSE между воркерами)
    REDIS_HOST: str = "localhost"
    REDIS_PORT: int = 6379
    REDIS_DB: int = 0
    REDIS_PASSWORD: str | None = None

    # Приложение
    APP_HOST: IPv4Address | AnyUrl = IPv4Address("0.0.0.0")
    APP_PORT: int = 8000
    APP_WORKERS: int = 1
    APP_NAME: str = "Chess Backend"
    APP_VERSION: str = "0.1.0"

    # JWT-авторизация и активная сессия (одно устройство одновременно)
    JWT_SECRET_KEY: str
    JWT_ALGORITHM: str = "HS256"
    JWT_ACCESS_TOKEN_EXPIRE_MINUTES: int = 1440
    SESSION_TTL_MINUTES: int = 30

    # Таймаут ожидания переподключения игрока в лобби (в секундах)
    LOBBY_DISCONNECT_TIMEOUT_SECONDS: int = 20

    # Google OAuth (Google Identity Services — ID Token)
    GOOGLE_CLIENT_ID: str | None = None

    # CORS: списки в env пишутся через запятую.
    # `*` разрешает любой домен, но несовместим с CORS_ALLOW_CREDENTIALS=true.
    CORS_ORIGINS: Annotated[list[str], NoDecode] = ["*"]
    CORS_ALLOW_CREDENTIALS: bool = False
    CORS_ALLOW_METHODS: Annotated[list[str], NoDecode] = ["*"]
    CORS_ALLOW_HEADERS: Annotated[list[str], NoDecode] = ["*"]

    @field_validator("CORS_ORIGINS", "CORS_ALLOW_METHODS", "CORS_ALLOW_HEADERS", mode="before")
    @classmethod
    def split_comma_separated(cls, v: str | list[str]) -> list[str]:
        """Позволяет писать в env список через запятую: `a, b, c`."""
        if isinstance(v, str):
            return [item.strip() for item in v.split(",") if item.strip()]
        return v

    @field_validator("REDIS_PASSWORD", "GOOGLE_CLIENT_ID", mode="before")
    @classmethod
    def empty_str_to_none(cls, v: str | None) -> str | None:
        """Пустая строка в env трактуется как отсутствие значения."""
        if isinstance(v, str) and not v.strip():
            return None
        return v

    @model_validator(mode="after")
    def validate_cors(self) -> "Settings":
        # Браузер отклонит ответ с `*` и cookies сразу — лучше упасть на старте
        if self.CORS_ALLOW_CREDENTIALS and "*" in self.CORS_ORIGINS:
            raise ValueError("CORS_ALLOW_CREDENTIALS=true несовместим с CORS_ORIGINS=*: перечислите домены явно")
        return self

    @field_validator("POSTGRES_PORT", "APP_PORT", "REDIS_PORT")
    @classmethod
    def validate_port(cls, v: int) -> int:
        if not 1 <= v <= 65535:
            raise ValueError("Port must be between 1 and 65535")
        return v

    @property
    def database_url(self) -> str:
        """Строка подключения к PostgreSQL."""
        return str(
            PostgresDsn.build(
                scheme=self.DB_SCHEME,
                username=self.POSTGRES_USER,
                password=self.POSTGRES_PASSWORD,
                host=self.POSTGRES_HOST,
                port=self.POSTGRES_PORT,
                path=self.POSTGRES_DB,
            )
        )

    @property
    def redis_url(self) -> str:
        """Строка подключения к Redis."""
        auth = f":{self.REDIS_PASSWORD}@" if self.REDIS_PASSWORD else ""
        return f"redis://{auth}{self.REDIS_HOST}:{self.REDIS_PORT}/{self.REDIS_DB}"

    model_config = SettingsConfigDict(
        env_file=ENV_FILE,
        env_file_encoding="utf-8",
        extra="ignore",
    )


@lru_cache
def get_settings() -> Settings:
    """Возвращает кешированный экземпляр настроек."""
    return Settings()


settings = get_settings()
