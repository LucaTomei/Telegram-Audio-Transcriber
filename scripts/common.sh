#!/usr/bin/env bash
set -euo pipefail

SERVICE_NAME="telegram-audio-transcriber"
DATA_VOLUME="telegram_audio_transcriber_data"
WITH_AI=0
COMPOSE_FILES=(-f docker-compose.yml)

set_compose_files() {
  if [[ "${WITH_AI:-0}" == "1" ]]; then
    COMPOSE_FILES=(-f docker-compose.yml -f docker-compose.ai.yml)
  else
    COMPOSE_FILES=(-f docker-compose.yml)
  fi
}

compose() {
  docker compose "${COMPOSE_FILES[@]}" "$@"
}

usage_flag() {
  case "${1:-}" in
    --with-ai)
      WITH_AI=1
      ;;
    "")
      WITH_AI=0
      ;;
    *)
      echo "Unknown option: $1" >&2
      echo "Usage: $0 [--with-ai]" >&2
      exit 2
      ;;
  esac
  set_compose_files
}

require_command() {
  if ! command -v "$1" >/dev/null 2>&1; then
    echo "Missing required command: $1" >&2
    exit 1
  fi
}

check_docker() {
  require_command docker
  docker --version >/dev/null
  docker compose version >/dev/null
  docker info >/dev/null
}

ensure_env_file() {
  if [[ ! -f .env ]]; then
    cp .env.example .env
    chmod 600 .env
    echo "Created .env from .env.example. Fill it before starting the service." >&2
  else
    chmod 600 .env
  fi
}

env_value() {
  local key="$1"
  local line
  line="$(grep -E "^${key}=" .env 2>/dev/null | tail -n 1 || true)"
  line="${line#*=}"
  line="${line%\"}"
  line="${line#\"}"
  line="${line%\'}"
  line="${line#\'}"
  printf '%s' "$line"
}

require_env() {
  local key="$1"
  if [[ -z "$(env_value "$key")" ]]; then
    echo "Missing required value in .env: $key" >&2
    exit 1
  fi
}

validate_env() {
  require_env TELEGRAM_BOT_TOKEN
  require_env TELEGRAM_ADMIN_USER_ID
  local ai_enabled
  ai_enabled="$(env_value AI_ENABLED | tr '[:upper:]' '[:lower:]')"
  if [[ "$ai_enabled" == "true" || "$ai_enabled" == "1" || "$ai_enabled" == "yes" ]]; then
    require_env AI_API_KEY
  fi
}

show_status() {
  compose ps
  compose logs --tail=200 "$SERVICE_NAME" || true
}
