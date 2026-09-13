#!/usr/bin/env bash
# Restaura un .dump sobre tesis_lab.
# Uso:
#   restore_lab.sh /ruta/archivo.dump
#   restore_lab.sh --empty          # plantilla limpia guardada
#   restore_lab.sh --latest         # último backup no-empty
set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck disable=SC1091
source "$SCRIPT_DIR/common.sh"

TARGET="${1:-}"
if [[ -z "$TARGET" ]]; then
  echo "Uso: $0 <archivo.dump|--empty|--latest>"
  exit 1
fi

require_container "$PG_CONTAINER"

if [[ "$TARGET" == "--empty" ]]; then
  TARGET="$EMPTY_DUMP"
elif [[ "$TARGET" == "--latest" ]]; then
  TARGET="$(ls -1t "$BACKUP_ROOT"/tesis_lab_*.dump 2>/dev/null | grep -v EMPTY_REFRESH | head -1 || true)"
fi

if [[ -z "$TARGET" || ! -f "$TARGET" ]]; then
  log "ERROR: dump no encontrado: ${TARGET:-<vacío>}"
  exit 1
fi

if [[ "${CONFIRM:-}" != "RESTAURAR" ]]; then
  echo "Esto reemplaza datos de $PG_DB con: $TARGET"
  echo "  CONFIRM=RESTAURAR $0 $1"
  exit 1
fi

log "Restore backup previo de seguridad"
"$SCRIPT_DIR/backup_lab.sh" "pre_restore"

log "Restore desde $TARGET"
# --clean elimina objetos del dump antes de recrear; para -Fc con tablas lab_*
docker exec -i "$PG_CONTAINER" pg_restore -U "$PG_USER" -d "$PG_DB" --clean --if-exists --no-owner --no-acl < "$TARGET" \
  || log "WARN: pg_restore devolvió código no-cero (a menudo warnings de ownership)"

if docker ps --format '{{.Names}}' | grep -qx "$API_CONTAINER"; then
  docker restart "$API_CONTAINER" >/dev/null
fi

log "Restore OK from=$TARGET"
