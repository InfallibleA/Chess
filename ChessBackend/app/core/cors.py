from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import Settings


def add_cors_middleware(app: FastAPI, *, config: Settings) -> None:
    """Настраивает CORS для браузерных запросов фронтенда.

    Домены задаются в `CORS_ORIGINS` через запятую, `*` разрешает любой домен.
    Авторизация в проекте — Bearer-токен, поэтому cookies по умолчанию выключены
    (`CORS_ALLOW_CREDENTIALS=false`).
    """
    app.add_middleware(
        CORSMiddleware,
        allow_origins=config.CORS_ORIGINS,
        allow_credentials=config.CORS_ALLOW_CREDENTIALS,
        allow_methods=config.CORS_ALLOW_METHODS,
        allow_headers=config.CORS_ALLOW_HEADERS,
        max_age=600,
    )
