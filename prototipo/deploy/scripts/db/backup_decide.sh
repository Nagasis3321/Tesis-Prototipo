#!/usr/bin/env bash
# Decisión diaria (cron 00:05): backup cada N días O si el día anterior tuvo mucho tráfico.
set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck disable=SC1091
source "$SCRIPT_DIR/common.sh"

require_container "$PG_CONTAINER"

YDAY="$(TZ=America/Sao_Paulo date -d 'yesterday' +'%Y-%m-%d' 2>/dev/null || TZ=America/Sao_Paulo date -v-1d +'%Y-%m-%d')"

# lab_traces.at / lab_participants.created_at son VARCHAR ISO; prefijo YYYY-MM-DD alcanza.
TRACES="$(docker exec "$PG_CONTAINER" psql -U "$PG_USER" -d "$PG_DB" -Atqc \
  "SELECT COUNT(*) FROM lab_traces WHERE at LIKE '${YDAY}%';")"
PARTS="$(docker exec "$PG_CONTAINER" psql -U "$PG_USER" -d "$PG_DB" -Atqc \
  "SELECT COUNT(*) FROM lab_participants WHERE created_at LIKE '${YDAY}%';")"

HIGH_TRAFFIC=0
if [[ "${TRACES:-0}" -ge "$TRAFFIC_TRACES_THRESHOLD" ]] || \
   [[ "${PARTS:-0}" -ge "$TRAFFIC_PARTICIPANTS_THRESHOLD" ]]; then
  HIGH_TRAFFIC=1
fi

DAYS_SINCE=999
if [[ -f "$MARKER_FILE" ]]; then
  LAST_STAMP="$(awk '{print $1}' "$MARKER_FILE" | head -1)"
  if [[ -n "$LAST_STAMP" && ${#LAST_STAMP} -ge 8 ]]; then
    Y="${LAST_STAMP:0:4}"; M="${LAST_STAMP:4:2}"; D="${LAST_STAMP:6:2}"
    LAST_EPOCH="$(date -u -d "${Y}-${M}-${D}" +%s 2>/dev/null || echo 0)"
    NOW_EPOCH="$(date -u +%s)"
    if [[ "${LAST_EPOCH:-0}" -gt 0 ]]; then
      DAYS_SINCE=$(( (NOW_EPOCH - LAST_EPOCH) / 86400 ))
    fi
  fi
fi

log "Decide day=$YDAY traces=$TRACES parts=$PARTS high=$HIGH_TRAFFIC days_since_backup=$DAYS_SINCE threshold_traces=$TRAFFIC_TRACES_THRESHOLD every=${BACKUP_EVERY_DAYS}d"

if [[ "$HIGH_TRAFFIC" -eq 1 ]]; then
  "$SCRIPT_DIR/backup_lab.sh" "traffic_${YDAY}"
  exit 0
fi

if [[ "$DAYS_SINCE" -ge "$BACKUP_EVERY_DAYS" ]]; then
  "$SCRIPT_DIR/backup_lab.sh" "schedule_${BACKUP_EVERY_DAYS}d"
  exit 0
fi

log "Skip backup (sin tráfico alto y último backup hace ${DAYS_SINCE}d < ${BACKUP_EVERY_DAYS}d)"
