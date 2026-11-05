#!/bin/sh
# Render start command (D34). Free services have no pre-deploy step, so migrate here.
set -e
alembic upgrade head
exec uvicorn app.main:app --host 0.0.0.0 --port "${PORT:-10000}" --proxy-headers --forwarded-allow-ips='*'
