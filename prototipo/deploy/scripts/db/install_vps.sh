#!/usr/bin/env bash
# Instala scripts, roles, primer backup, plantilla vacía y contenedor de backup.
set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck disable=SC1091
source "$SCRIPT_DIR/common.sh"

chmod +x "$SCRIPT_DIR"/*.sh

"$SCRIPT_DIR/setup_roles.sh"
"$SCRIPT_DIR/backup_lab.sh" "install"
"$SCRIPT_DIR/save_empty_template.sh"

REPO_ROOT="${REPO_ROOT:-/home/isaac/Tesis-Prototipo}"
cd "$REPO_ROOT"
docker compose \
  -f prototipo/deploy/docker-compose.yml \
  -f prototipo/deploy/docker-compose.npm.yml \
  up -d db-backup

if command -v crontab >/dev/null 2>&1; then
  CRON_LINE="5 0 * * * $SCRIPT_DIR/backup_decide.sh >> $LOG_FILE 2>&1"
  EXISTING="$(crontab -l 2>/dev/null || true)"
  if ! echo "$EXISTING" | grep -Fq "backup_decide.sh"; then
    (echo "$EXISTING"; echo "$CRON_LINE") | crontab -
    log "Cron host instalado: $CRON_LINE"
  fi
else
  log "Sin crontab en host — usando contenedor tesis-db-backup"
fi

log "Install completo. Credenciales: $SECRETS_FILE"
docker ps --filter name=tesis-db-backup --format '{{.Names}} {{.Status}}'
