# Асинхронный сервис управления задачами

Сервис реализует асинхронную обработку задач с приоритетами. Основной стек: FastAPI, PostgreSQL, RabbitMQ, SQLAlchemy (async), Alembic, Dishka (DI), Structlog.

## Возможности

- REST API для создания, чтения, фильтрации и отмены задач.
- Фоновая обработка через воркер, подписанный на очередь RabbitMQ.
- Приоритеты задач (LOW, MEDIUM, HIGH) и блокировка записей для конкурентной обработки.
- Чистая архитектура: слой домена, application, инфраструктура, DI-конфигурация.
- Асинхронный доступ к базе данных и миграции Alembic.
- Покрытие unit и integration тестами (pytest, pytest-asyncio).
- Готовые Dockerfile и docker-compose для локального запуска всех сервисов.

## Структура проекта

```
src/
  app/                # точка входа FastAPI и маршруты
  application/        # прикладной слой и use-case сервисы
  domain/             # доменные сущности, интерфейсы, перечисления
  infrastructure/     # адаптеры БД, очередей, DI, конфигурация
  worker/             # асинхронный воркер, потребляющий очередь RabbitMQ
migrations/           # скрипты Alembic
tests/                # модульные и интеграционные тесты
docker/               # Dockerfile для API и воркера
```

## Запуск

### Требования

- Python 3.10+
- Poetry
- Docker и Docker Compose

### Локальная среда

```bash
poetry install
cp .env.example .env
docker compose up -d db rabbitmq
poetry run alembic upgrade head
poetry run uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

Запуск воркера в отдельном окне:

```bash
poetry run python -m worker.run
```

### Тесты

```bash
poetry run pytest
```

### Запуск в Docker

```bash
cp .env.example .env
docker compose up --build
```

Команда поднимет API, воркер, PostgreSQL и RabbitMQ. Логи: `docker compose logs -f api worker`.

## API

Документация OpenAPI доступна по адресу `/docs`.

Доступные конечные точки:

- `POST /api/v1/tasks` — создание задачи.
- `GET /api/v1/tasks` — список задач с фильтрами и пагинацией.
- `GET /api/v1/tasks/{task_id}` — подробности по задаче.
- `GET /api/v1/tasks/{task_id}/status` — только статус.
- `DELETE /api/v1/tasks/{task_id}` — отмена задачи.

## Конфигурация

Все переменные окружения перечислены в `.env.example`. Можно переопределить строки подключения через `DATABASE_URL` и `RABBITMQ_URL` (например, для тестов или использования внешних сервисов).
