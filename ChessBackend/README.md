# Chess Backend

Бекенд-сервис для онлайн-шахмат на **FastAPI**, **SQLAlchemy 2.0 (async)**, **Alembic**, **Dishka**, **PostgreSQL** и **Redis Pub/Sub**.

## Стек технологий

- **Python 3.12+** и менеджер пакетов **uv**
- **FastAPI** — HTTP API и автодокументация OpenAPI/Swagger
- **Dishka** — Dependency Injection (`APP` / `REQUEST` скоупы)
- **SQLAlchemy 2.0 (asyncio) + asyncpg** — асинхронная работа с PostgreSQL
- **Redis Pub/Sub (`redis.asyncio`)** — реалтайм-доставка SSE-событий между воркерами и репликами
- **Alembic** — миграции базы данных (включая заполнение справочника фигур)
- **python-chess** — валидация ходов, шаха, мата, пата, рокировки, взятия на проходе и превращения пешки
- **PyJWT + bcrypt** — JWT-авторизация и хеширование паролей
- **Ruff** — линтер и форматтер
- **Docker + Docker Compose** — контейнеризация сервиса и БД

## Структура проекта

```text
ChessBackend/
├── alembic/                 # Конфигурация и ревизии миграций Alembic
│   ├── env.py
│   ├── script.py.mako
│   └── versions/
├── app/
│   ├── auth/                # Регистрация, вход, JWT-аутентификация, управление пользователями
│   ├── core/                # Ядро: DI, БД, базовые модели/репозитории/схемы, CORS, исключения
│   ├── game/                # Игровая часть: лобби, справочник фигур, ходы, chess_engine и game_service
│   ├── health/              # Liveness (/health) и readiness (/health/ready) пробы
│   ├── users/               # Модель, репозиторий, сервис, схемы пользователей и CLI
│   ├── config.py            # Типизированные настройки (pydantic-settings)
│   ├── definitions.py       # Пути проекта
│   ├── main.py              # Точка входа FastAPI-приложения
│   └── routers.py           # Регистрация роутеров
├── alembic.ini
├── docker-compose.yml
├── Dockerfile
├── pyproject.toml
├── uv.lock
└── .env.example
```

## Переменные окружения

Скопируйте `.env.example` в `.env` и при необходимости скорректируйте значения:

```bash
cp .env.example .env
```

| Переменная | Обязательна | По умолчанию | Описание |
| --- | :---: | --- | --- |
| `DB_SCHEME` | нет | `postgresql+asyncpg` | Схема подключения SQLAlchemy |
| `POSTGRES_HOST` | нет | `localhost` | Хост PostgreSQL |
| `POSTGRES_PORT` | нет | `5432` | Порт PostgreSQL |
| `POSTGRES_DB` | **да** | — | Имя базы данных |
| `POSTGRES_USER` | **да** | — | Пользователь PostgreSQL |
| `POSTGRES_PASSWORD` | **да** | — | Пароль PostgreSQL |
| `DB_POOL_SIZE` | нет | `5` | Размер пула соединений |
| `DB_MAX_OVERFLOW` | нет | `10` | Макс. доп. соединений сверх пула |
| `REDIS_HOST` | нет | `localhost` | Хост Redis |
| `REDIS_PORT` | нет | `6379` | Порт Redis |
| `REDIS_DB` | нет | `0` | Индекс базы Redis |
| `REDIS_PASSWORD` | нет | — | Пароль Redis (опционально) |
| `APP_HOST` | нет | `0.0.0.0` | Хост HTTP-сервера |
| `APP_PORT` | нет | `8000` | Порт HTTP-сервера |
| `APP_WORKERS` | нет | `1` | Количество воркеров в Docker (по умолчанию `2` в `docker-compose.yml`) |
| `APP_NAME` | нет | `Chess Backend` | Название приложения (Swagger) |
| `APP_VERSION` | нет | `0.1.0` | Версия приложения |
| `JWT_SECRET_KEY` | **да** | — | Секретный ключ подписи JWT (`openssl rand -hex 32`) |
| `JWT_ALGORITHM` | нет | `HS256` | Алгоритм подписи JWT |
| `JWT_ACCESS_TOKEN_EXPIRE_MINUTES` | нет | `1440` | Время жизни access-токена (в минутах) |
| `CORS_ORIGINS` | нет | `*` | Разрешённые origin через запятую |
| `CORS_ALLOW_CREDENTIALS` | нет | `false` | Разрешить передачу credentials (несовместимо с `*`) |
| `CORS_ALLOW_METHODS` | нет | `*` | Разрешённые HTTP-методы через запятую |
| `CORS_ALLOW_HEADERS` | нет | `*` | Разрешённые заголовки через запятую |

## Запуск через Docker Compose

Самый быстрый способ поднять PostgreSQL, автоматически применить миграции и запустить API:

```bash
docker compose up --build
```

После запуска сервис доступен по адресу `http://localhost:8000`, документация Swagger — `http://localhost:8000/docs`.

Остановка контейнеров:

```bash
docker compose down
```

Полная очистка вместе с томом БД:

```bash
docker compose down -v
```

## Локальная разработка (uv)

1. Установите зависимости:

```bash
uv sync
```

2. Поднимите PostgreSQL и Redis (контейнеры из Docker Compose):

```bash
docker compose up -d postgres redis
```

3. Примените миграции:

```bash
uv run alembic upgrade head
```

4. Запустите dev-сервер с автоперезагрузкой:

```bash
uv run fastapi dev
```

## Миграции (Alembic)

Создать новую миграцию после изменения ORM-моделей (новые модели должны быть импортированы в `alembic/env.py`):

```bash
uv run alembic revision --autogenerate -m "описание изменений"
```

Применить миграции:

```bash
uv run alembic upgrade head
```

Откатить последнюю миграцию:

```bash
uv run alembic downgrade -1
```

## CLI управления пользователями

Создание первого администратора (локально):

```bash
uv run python -m app.users.cli create-admin
```

Или внутри запущенного Docker-контейнера:

```bash
docker compose exec backend python -m app.users.cli create-admin
```

## Линтинг и форматирование

```bash
uv run ruff check .
uv run ruff format --check .
```

Автоисправление и форматирование:

```bash
uv run ruff check --fix .
uv run ruff format .
```

## API эндпоинты

### Health

| Метод | Путь | Доступ | Описание |
| --- | --- | --- | --- |
| `GET` | `/health` | Публичный | Liveness-проба сервиса |
| `GET` | `/health/ready` | Публичный | Readiness-проба (проверяет подключение к PostgreSQL и Redis) |

### Авторизация и пользователи (`/api/auth`)

| Метод | Путь | Доступ | Описание |
| --- | --- | --- | --- |
| `POST` | `/api/auth/register` | Публичный | Регистрация пользователя (роль `client`) |
| `POST` | `/api/auth/login` | Публичный | Вход по логину и паролю, получение Bearer JWT |
| `GET` | `/api/auth/me` | Авторизованный | Информация о текущем пользователе |
| `GET` | `/api/auth/users` | Только `admin` | Постраничный список пользователей с фильтрами `login` и `role` |
| `POST` | `/api/auth/users/{user_id}/block` | Только `admin` | Блокировка пользователя |
| `POST` | `/api/auth/users/{user_id}/unblock` | Только `admin` | Разблокировка пользователя |

### Шахматные лобби, фигуры и ходы (`/api/lobbies`, `/api/figures`)

| Метод | Путь | Доступ | Описание |
| --- | --- | --- | --- |
| `GET` | `/api/figures` | Авторизованный | Справочник шахматных фигур (12 записей) |
| `POST` | `/api/lobbies` | Авторизованный | Создать пустое лобби (`creator_id = текущий пользователь`, выставляет `is_lobby_created = true`; повторное создание — `409`) |
| `GET` | `/api/lobbies` | Авторизованный | Список лобби в статусе `waiting` для присоединения |
| `GET` | `/api/lobbies/my` | Авторизованный | Список партий текущего пользователя (опциональный фильтр `?status=waiting\|active\|finished`) |
| `GET` | `/api/lobbies/{lobby_id}` | Авторизованный | Состояние лобби (`creator_id`, `creator_login`, `fen`, `turn`, `status`, `white_ready`, `black_ready`, `waiting_players`, `winner_*`) |
| `GET` | `/api/lobbies/{lobby_id}/events` | Авторизованный (`Bearer` или `?token=`) | SSE-поток (`snapshot`, `player_joined`, `player_left`, `side_changed`, `ready_changed`, `game_started`, `move`, `resigned`) |
| `POST` | `/api/lobbies/{lobby_id}/join` | Авторизованный | Войти в лобби (вход в чужое при `is_lobby_created = true` запрещён — `409`) |
| `POST` | `/api/lobbies/{lobby_id}/side` | Авторизованный | Выбрать/сменить сторону (`white`, `black` или `null` — в зону ожидания) |
| `POST` | `/api/lobbies/{lobby_id}/ready` | Выбравший сторону | Подтвердить или снять готовность (`{"ready": true\|false}`); при готовности обоих сторон партия стартует |
| `POST` | `/api/lobbies/{lobby_id}/leave` | Авторизованный | Покинуть лобби (выход создателя в `waiting` закрывает лобби и сбрасывает `is_lobby_created`) |
| `POST` | `/api/lobbies/{lobby_id}/resign` | Участник лобби | Сдаться (`status → finished`, победа соперника) |
| `POST` | `/api/lobbies/{lobby_id}/moves` | Игрок текущего хода | Совершить ход с полной валидацией через `python-chess` |
| `GET` | `/api/lobbies/{lobby_id}/moves` | Авторизованный | История ходов в лобби (включая `figure_name` и `figure_color`) |
