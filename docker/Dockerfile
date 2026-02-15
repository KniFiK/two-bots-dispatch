FROM python:3.12-slim

WORKDIR /app

# Сразу копируем весь проект
COPY . /app

# Нужен sync-драйвер для Alembic (миграции)
RUN pip install --no-cache-dir "psycopg[binary]"

# Ставим зависимости проекта (editable)
RUN pip install --no-cache-dir -e .

CMD ["python", "-V"]
