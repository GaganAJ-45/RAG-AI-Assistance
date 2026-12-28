# syntax=docker/dockerfile:1
FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

COPY requirements.txt ./
RUN python -m pip install --upgrade pip \
    && python -m pip install -r requirements.txt

COPY backend ./backend
COPY frontend ./frontend
COPY alembic.ini AGENTS.md DESIGN.md README.md ./

RUN groupadd --system app \
    && useradd --system --gid app --home-dir /app --shell /usr/sbin/nologin app \
    && mkdir -p /app/storage/uploads /app/storage/processed /app/storage/chroma_db \
    && chown -R app:app /app

USER app:app
WORKDIR /app

EXPOSE 8000

# PORT is injected by Railway; 8000 remains the local container default.
CMD ["sh", "-c", "exec python -m uvicorn app.main:app --app-dir /app/backend --host 0.0.0.0 --port ${PORT:-8000} --no-access-log"]
