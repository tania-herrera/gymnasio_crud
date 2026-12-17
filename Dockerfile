FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

# Instalar dependencias del sistema
RUN apt-get update && apt-get install -y --no-install-recommends \
        gettext \
    && rm -rf /var/lib/apt/lists/*

# Instalar uv
COPY --from=ghcr.io/astral-sh/uv:latest /uv /bin/uv

WORKDIR /app

# Copiar dependencias primero para aprovechar caché de capas
COPY gym/pyproject.toml gym/uv.lock ./
RUN uv sync --frozen --no-dev --group mysql

# Copiar el código de la aplicación
COPY gym/ .
COPY assets/ /assets/

# Usuario no root
RUN useradd --no-create-home --shell /bin/false appuser \
    && mkdir -p /app/logs /app/staticfiles \
    && chown -R appuser /app /assets
ENV UV_CACHE_DIR=/tmp/uv-cache

USER appuser

EXPOSE 8000
