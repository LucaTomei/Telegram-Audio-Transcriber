#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")/.."
source scripts/common.sh

check_docker
mkdir -p backups
timestamp="$(date +%Y%m%d_%H%M%S)"
backup_name="app.db.${timestamp}.backup"

if ! docker volume inspect "$DATA_VOLUME" >/dev/null 2>&1; then
  echo "Data volume does not exist yet: $DATA_VOLUME" >&2
  exit 0
fi

docker run --rm \
  -v "${DATA_VOLUME}:/data:ro" \
  -v "$(pwd)/backups:/backup" \
  busybox:1.36 \
  sh -c 'if [ -f /data/app.db ]; then cp /data/app.db "/backup/$0"; else echo "Database not found yet: /data/app.db" >&2; fi' \
  "$backup_name"

if [[ -f "backups/$backup_name" ]]; then
  echo "Backup written: backups/$backup_name"
fi
