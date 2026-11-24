# Backend API + worker image (D14, D15). Same image, different command.
FROM python:3.14-slim AS base

COPY --from=ghcr.io/astral-sh/uv:0.13.7 /uv /uvx /usr/local/bin/

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=never \
    PATH="/app/.venv/bin:$PATH"

WORKDIR /app

# Dependencies first, so code changes don't reinstall them.
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-install-project --no-dev

COPY . .

# /var/data/media: image files with STORAGE_BACKEND=local (D43). A fresh named
# volume mounted there (compose.prod) copies this owner.
RUN useradd --system --uid 10001 app && mkdir -p /var/data/media && chown -R app /app /var/data/media
USER app

EXPOSE 8000
# No uvicorn proxy headers: app.core.proxy picks the client IP safely (D39).
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--no-proxy-headers"]

# Dev target: with dev tools, used by compose.yaml (code is bind-mounted).
FROM base AS dev
USER root
RUN uv sync --frozen --no-install-project
USER app
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--reload"]

# Production on Render. Keep this stage last: Render builds the last stage and has no
# target option. It starts as root only so render-start.sh can hand the Render Disk
# (mounted root-owned) to `app`; everything then runs as `app` (D43).
FROM base AS prod
USER root
