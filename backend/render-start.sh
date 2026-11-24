#!/bin/sh
# Render start command (D34). Free services have no pre-deploy step, so migrate here.
set -e
alembic upgrade head
# No uvicorn proxy headers: CLIENT_IP_SOURCE=true-client-ip in render.yaml (D39).
exec uvicorn app.main:app --host 0.0.0.0 --port "${PORT:-10000}" --no-proxy-headers
