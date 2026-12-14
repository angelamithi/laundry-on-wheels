#!/usr/bin/env bash
# Nightly database backup. Add to crontab on the VPS:
#   15 2 * * * cd ~/laundry-on-wheels && bash scripts/backup.sh >> backups/backup.log 2>&1
# Then copy the backups folder OFF the server regularly (a backup on the same VPS dies with it).
set -euo pipefail
mkdir -p backups
f="backups/laundry-$(date +%Y%m%d-%H%M).sql.gz"
docker compose exec -T db pg_dump -U laundry laundry | gzip > "$f"
find backups -name 'laundry-*.sql.gz' -mtime +14 -delete
echo "$(date) saved $f"
