# API Gateway (Nginx)

Единая точка входа для `ChessBackend` и будущего `ChessFrontend`: балансировка между репликами бэкенда, защита от спама (`limit_req` / `limit_conn`), корректное проксирование SSE и раздача SPA-статики.

## Структура

```text
API-Gateway/
├── Dockerfile                  # Образ nginx:1.27-alpine
├── nginx.conf                  # Глобальные настройки, безопасный log_format, зоны лимитов
├── snippets/
│   └── proxy_headers.conf      # Общие заголовки проксирования (X-Real-IP, X-Forwarded-*)
├── conf.d/
│   └── default.conf            # upstream chess_backend и маршрутизация по location
└── html/
    └── index.html              # Заглушка до подключения ChessFrontend
```

## Запуск полного стека (из корня `Chess/`)

```bash
docker compose up --build -d
```

По умолчанию поднимаются:
- `nginx` на порту `80` (можно переопределить: `GATEWAY_PORT=8080 docker compose up -d`)
- `2` реплики `backend` по `2` воркера в каждой (`BACKEND_REPLICAS`, `APP_WORKERS`) — порт `8000` наружу **не** открыт
- `postgres`, `redis`, `migrations` — только во внутренней сети Docker

Проверка:
- `http://localhost/` — заглушка фронтенда (позже SPA)
- `http://localhost/docs` — Swagger UI
- `http://localhost/health` — liveness-проба бэкенда
- `http://localhost/health/ready` — закрыта наружу (`404`), используется для внутренних Docker healthcheck

## Настроенные лимиты (на один IP)

При превышении лимитов Nginx возвращает `429 Too Many Requests` в JSON-формате `{"detail": "..."}`:

| Маршрут | Частота (`limit_req`) | Одновременные соединения (`limit_conn`) | Примечание |
| --- | --- | --- | --- |
| `POST /api/auth/login`, `/api/auth/register` | `5 req/min`, `burst=5` | `3` | Защита CPU (`bcrypt`) и от брутфорса |
| `GET /api/lobbies/{id}/events` | — | `5` | SSE: `proxy_buffering off`, `gzip off`, таймаут `1h` |
| `/api/*` | `10 req/s`, `burst=20` | `10` | Остальной REST API |
| `/docs`, `/redoc`, `/openapi.json` | `10 req/s`, `burst=10` | `5` | В проде рекомендуется убрать из `default.conf` |

## Безопасность логов

SSE-эндпоинт поддерживает `?token=<jwt>` для браузерного `EventSource`. В `nginx.conf` используется формат `safe_main` с `$uri` вместо `$request`, поэтому query-параметры и JWT не попадают в `access.log`.

## Масштабирование реплик

```bash
BACKEND_REPLICAS=3 docker compose up -d
docker compose exec nginx nginx -s reload
```

> Следите за лимитом соединений PostgreSQL: `BACKEND_REPLICAS × APP_WORKERS × (DB_POOL_SIZE + DB_MAX_OVERFLOW)` должно быть меньше `max_connections` (по умолчанию `100`).

## Подключение `ChessFrontend`

После сборки SPA (`ChessFrontend/dist`) раскомментируйте в корневом `docker-compose.yml`:

```yaml
    volumes:
      - ./ChessFrontend/dist:/usr/share/nginx/html:ro
```
