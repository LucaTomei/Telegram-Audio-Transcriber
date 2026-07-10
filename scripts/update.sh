#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")/.."
source scripts/common.sh

usage_flag "${1:-}"
check_docker
ensure_env_file
validate_env

scripts/backup.sh
git pull --ff-only
compose config >/dev/null
compose pull
compose up -d
show_status
