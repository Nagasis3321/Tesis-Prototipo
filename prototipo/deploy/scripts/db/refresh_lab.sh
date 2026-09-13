#!/usr/bin/env bash
# Limpieza TOTAL del laboratorio. Obliga CONFIRM=BORRAR_TODO.
# 1) backup previo  2) TRUNCATE todas las lab_*  3) flush Redis  4) restart API
# 5) guarda dump vacío reutilizable en tesis_lab_EMPTY_REFRESH.dump
set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck disable=SC1091
source "$SCRIPT_DIR/common.sh"

if [[ "${CONFIRM:-}" != "BORRAR_TODO" ]]; then
  echo "Abortado. Para vaciar la BD por completo:"
  echo "  CONFIRM=BORRAR_TODO $0"
  exit 1
fi

require_container "$PG_CONTAINER"
require_container "$REDIS_CONTAINER"
require_container "$API_CONTAINER"

log "Refresh: backup previo"
"$SCRIPT_DIR/backup_lab.sh" "pre_refresh"

log "Refresh: TRUNCATE CASCADE de tablas lab_*"
docker exec -i "$PG_CONTAINER" psql -U "$PG_USER" -d "$PG_DB" <<'SQL'
DO $$
DECLARE r RECORD;
BEGIN
  FOR r IN
    SELECT tablename FROM pg_tables
    WHERE schemaname = 'public' AND tablename LIKE 'lab_%'
  LOOP
    EXECUTE format('TRUNCATE TABLE %I RESTART IDENTITY CASCADE', r.tablename);
  END LOOP;
END
$$;
SQL

log "Refresh: FLUSHDB Redis lab"
docker exec "$REDIS_CONTAINER" redis-cli FLUSHDB >/dev/null

log "Refresh: restart API (bootstrap empty_state si no hay protocol)"
docker restart "$API_CONTAINER" >/dev/null
sleep 8
for _ in 1 2 3 4 5 6 7 8 9 10; do
  if docker exec "$API_CONTAINER" python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/v1/health')" >/dev/null 2>&1; then
    break
  fi
  sleep 3
done

log "Refresh: guardar plantilla vacía $EMPTY_DUMP"
docker exec "$PG_CONTAINER" pg_dump -U "$PG_USER" -d "$PG_DB" -Fc -Z 9 > "$EMPTY_DUMP"
chmod 600 "$EMPTY_DUMP"

COUNTS="$(docker exec "$PG_CONTAINER" psql -U "$PG_USER" -d "$PG_DB" -Atqc \
  "SELECT string_agg(c, ', ') FROM (
     SELECT format('%s=%s', relname, n_live_tup)
     FROM pg_stat_user_tables WHERE relname LIKE 'lab_%' ORDER BY relname
   ) t(c);")"
log "Refresh OK empty_dump=$EMPTY_DUMP counts≈ $COUNTS"
echo "$EMPTY_DUMP"
