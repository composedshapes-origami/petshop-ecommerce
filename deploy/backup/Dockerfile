# Nightly pg_dump + off-site copy (N4). Restore steps: docs/runbook.md (M7).
FROM postgres:17-alpine
RUN apk add --no-cache rclone tzdata
COPY backup.sh /usr/local/bin/backup.sh
RUN chmod +x /usr/local/bin/backup.sh \
 && echo "0 19 * * * /usr/local/bin/backup.sh" > /etc/crontabs/root
# 19:00 UTC = 02:00 WIB
CMD ["crond", "-f", "-l", "8"]
