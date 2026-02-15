# Dispatch Service (Irkutsk)

Проект реализует диспетчерскую модель для сервиса "грузчики + разнорабочие" с двумя Telegram-ботами и общим backend.

## Состав
- `apps/client_bot` — бот клиентов (создание и трекинг заявок).
- `apps/worker_bot` — бот исполнителей (онбординг, профиль, смена, заказы).
- `core` — общая доменная логика: конфиг, БД, модели, сервисы тарифов/назначения/страйков/XP.
- `migrations` — Alembic миграции.
- `docker` — Dockerfile и docker-compose.

## Технологии
- Python 3.12
- aiogram 3
- PostgreSQL
- SQLAlchemy 2.0 async + asyncpg
- Alembic

## Быстрый старт (локально через Docker)
1. Скопировать env:
   ```bash
   cp .env.example .env
   ```
2. Заполнить токены ботов.
3. Запустить сервисы:
   ```bash
   docker compose -f docker/docker-compose.yml up --build
   ```
4. Применить миграции (в отдельной сессии):
   ```bash
   docker compose -f docker/docker-compose.yml run --rm client_bot alembic upgrade head
   ```

## Запуск без Docker
```bash
python3.12 -m venv .venv
source .venv/bin/activate
pip install -e .[dev]
cp .env.example .env
alembic upgrade head
python -m apps.client_bot.main
python -m apps.worker_bot.main
```

## Менеджерский контур (MVP)
- Админ-команды в `WorkerBot`:
  - `/admin_block <worker_tg_id>`
  - `/admin_unblock <worker_tg_id>` (фиксирует `penalty_paid=True` у актуального страйка)
- Доступ ограничен `ADMIN_TELEGRAM_IDS`.

## Ключевые бизнес-правила
- Тарифы:
  - малая заявка (1-2 чел и 2-3 часа): min 500, fee 100, worker_rate=400 при min;
  - большая/длинная (>=3 чел или >=4 часа): min 400, fee 80.
- Клиент не выбирает работников, только видит статус прогресса.
- Автораспределение после окна сбора откликов (scheduler) по score.
- 2 no-show страйка за 30 дней -> авто BLOCKED.

## E2E сценарии
1. Малая заявка: создание -> сбор откликов -> автоназначение -> подтверждение -> завершение -> payout pending/paid.
2. Большая заявка: волны назначения, первый назначенный становится `coordinator`.
3. Два no-show: worker auto blocked; после `admin_unblock` + penalty-paid снимается блок.

## Примечания
- Выплаты исполнителям отмечаются менеджером вручную (`payouts`), без in-app баланса.
- Структуры для file_id фото/паспортов заложены в БД.
## Notes (important for maintenance)
- Alembic runs in sync mode, поэтому в `migrations/env.py` принудительно заменяем `postgresql+asyncpg` на `postgresql+psycopg` только для миграций (иначе `MissingGreenlet`).
- Проект в flat-layout, поэтому в `pyproject.toml` явно настроен package discovery для `apps` и `core`, иначе `pip install -e .` падает.
- В Dockerfile ставим `psycopg[binary]` чтобы миграции работали.
