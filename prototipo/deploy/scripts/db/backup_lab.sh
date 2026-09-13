#!/usr/bin/env bash
# Dump lógico de tesis_lab. Uso: backup_lab.sh [motivo]
set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck disable=SC1091
source "$SCRIPT_DIR/common.sh"

REASON="${1:-manual}"
require_container "$PG_CONTAINER"

STAMP="$(date -u +'%Y%m%dT%H%M%SZ')"
OUT="$BACKUP_ROOT/tesis_lab_${STAMP}_${REASON}.dump"

log "Backup inicio reason=$REASON -> $OUT"
docker exec "$PG_CONTAINER" pg_dump -U "$PG_USER" -d "$PG_DB" -Fc -Z 9 > "$OUT"
chmod 600 "$OUT"
echo "$STAMP $REASON $OUT" > "$MARKER_FILE"
chmod 600 "$MARKER_FILE"

# Retención
find "$BACKUP_ROOT" -maxdepth 1 -type f -name 'tesis_lab_*.dump' \
  ! -name 'tesis_lab_EMPTY_REFRESH.dump' \
  -mtime +"$RETENTION_DAYS" -delete 2>/dev/null || true

SIZE="$(du -h "$OUT" | awk '{print $1}')"
log "Backup OK size=$SIZE file=$OUT"
echo "$OUT"
