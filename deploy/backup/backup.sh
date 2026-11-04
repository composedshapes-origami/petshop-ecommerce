#!/bin/sh
# Dump the database, keep 14 daily + 8 weekly locally, copy to S3-compatible storage.
set -eu
: "${PGUSER:=${POSTGRES_USER:-petshop}}" "${PGDATABASE:=${POSTGRES_DB:-petshop}}"
export PGUSER PGDATABASE PGPASSWORD="${POSTGRES_PASSWORD:?}"

stamp=$(date -u +%Y%m%d-%H%M)
file="/backups/daily/${PGDATABASE}-${stamp}.dump"
mkdir -p /backups/daily /backups/weekly

# Custom format; TimescaleDB restores need timescaledb_pre_restore()/post_restore(), see runbook.
pg_dump --format=custom --no-owner --file="$file"

[ "$(date -u +%u)" = "7" ] && cp "$file" /backups/weekly/

ls -1t /backups/daily/*.dump  | tail -n +15 | xargs -r rm --
ls -1t /backups/weekly/*.dump | tail -n +9  | xargs -r rm --

if [ -n "${BACKUP_RCLONE_REMOTE:-}" ]; then
  rclone copy /backups "$BACKUP_RCLONE_REMOTE" --max-age 8d
fi
echo "backup ok: $file"
