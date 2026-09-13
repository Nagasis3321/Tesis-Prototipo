#!/usr/bin/env bash
# Variables compartidas para backups / roles / refresh del lab Postgres.
set -euo pipefail

REPO_ROOT="${REPO_ROOT:-/home/isaac/Tesis-Prototipo}"
BACKUP_ROOT="${BACKUP_ROOT:-/home/isaac/backups/tesis-lab}"
SECRETS_DIR="${SECRETS_DIR:-/home/isaac/.config/tesis-lab}"
SECRETS_FILE="${SECRETS_FILE:-$SECRETS_DIR/db.env}"
MARKER_FILE="${MARKER_FILE:-$BACKUP_ROOT/last_backup.txt}"
EMPTY_DUMP="${EMPTY_DUMP:-$BACKUP_ROOT/tesis_lab_EMPTY_REFRESH.dump}"
LOG_FILE="${LOG_FILE:-$BACKUP_ROOT/cron.log}"

PG_CONTAINER="${PG_CONTAINER:-tesis-postgres}"
REDIS_CONTAINER="${REDIS_CONTAINER:-tesis-redis}"
API_CONTAINER="${API_CONTAINER:-tesis-api}"
PG_USER="${PG_USER:-tesis}"
PG_DB="${PG_DB:-tesis_lab}"

# Tráfico “alto” en el día (ajustable en db.env): traces o participantes nuevos.
TRAFFIC_TRACES_THRESHOLD="${TRAFFIC_TRACES_THRESHOLD:-25}"
TRAFFIC_PARTICIPANTS_THRESHOLD="${TRAFFIC_PARTICIPANTS_THRESHOLD:-5}"
BACKUP_EVERY_DAYS="${BACKUP_EVERY_DAYS:-4}"
RETENTION_DAYS="${RETENTION_DAYS:-60}"

mkdir -p "$BACKUP_ROOT" "$SECRETS_DIR"

if [[ -f "$SECRETS_FILE" ]]; then
  # shellcheck disable=SC1090
  source "$SECRETS_FILE"
fi

log() {
  local msg="[$(date -u +'%Y-%m-%dT%H:%M:%SZ')] $*"
  echo "$msg" | tee -a "$LOG_FILE"
}

require_container() {
  local name="$1"
  if ! docker ps --format '{{.Names}}' | grep -qx "$name"; then
    log "ERROR: contenedor $name no está corriendo"
    exit 1
  fi
}

psql_rw() {
  docker exec -i "$PG_CONTAINER" psql -U "$PG_USER" -d "$PG_DB" "$@"
}
