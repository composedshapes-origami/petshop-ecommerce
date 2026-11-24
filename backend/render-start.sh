#!/bin/sh
# Render start command (D34). Free services have no pre-deploy step, so migrate here.
set -e

# The Render Disk (D43) is mounted root-owned. Give it to the app user, then drop root.
if [ "$(id -u)" = "0" ]; then
  if [ "${STORAGE_BACKEND:-s3}" = "local" ] && [ -n "${MEDIA_DIR:-}" ]; then
    mkdir -p "$MEDIA_DIR"
    chown app "$MEDIA_DIR"
  fi
  # HOME must change too: it is still /root, and asyncpg reads ~/.postgresql/postgresql.crt
  # for TLS, which `app` can't open (PermissionError from ssl load_cert_chain).
  export HOME=/app USER=app LOGNAME=app
  exec setpriv --reuid=app --regid=app --init-groups sh "$0" "$@"
fi

alembic upgrade head
# No uvicorn proxy headers: CLIENT_IP_SOURCE=true-client-ip in render.yaml (D39).
exec uvicorn app.main:app --host 0.0.0.0 --port "${PORT:-10000}" --no-proxy-headers
