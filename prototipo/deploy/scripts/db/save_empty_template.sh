#!/usr/bin/env bash
# Guarda plantilla limpia SIN tocar datos de producción:
# crea DB temporal solo-esquema → dump → drop.
set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck disable=SC1091
source "$SCRIPT_DIR/common.sh"

require_container "$PG_CONTAINER"
TMP_DB="tesis_lab_empty_tmp"

SCHEMA_ONLY="$BACKUP_ROOT/tesis_lab_SCHEMA_ONLY.sql"
docker exec "$PG_CONTAINER" pg_dump -U "$PG_USER" -d "$PG_DB" --schema-only > "$SCHEMA_ONLY"
chmod 600 "$SCHEMA_ONLY"
log "Schema SQL: $SCHEMA_ONLY"

docker exec -i "$PG_CONTAINER" psql -U "$PG_USER" -d postgres <<SQL
SELECT pg_terminate_backend(pid) FROM pg_stat_activity WHERE datname = '${TMP_DB}' AND pid <> pg_backend_pid();
DROP DATABASE IF EXISTS ${TMP_DB};
CREATE DATABASE ${TMP_DB} OWNER ${PG_USER};
SQL

docker exec -i "$PG_CONTAINER" psql -U "$PG_USER" -d "$TMP_DB" < "$SCHEMA_ONLY" >/dev/null
docker exec "$PG_CONTAINER" pg_dump -U "$PG_USER" -d "$TMP_DB" -Fc -Z 9 > "$EMPTY_DUMP"
chmod 600 "$EMPTY_DUMP"

docker exec -i "$PG_CONTAINER" psql -U "$PG_USER" -d postgres <<SQL
SELECT pg_terminate_backend(pid) FROM pg_stat_activity WHERE datname = '${TMP_DB}' AND pid <> pg_backend_pid();
DROP DATABASE IF EXISTS ${TMP_DB};
SQL

log "EMPTY_REFRESH listo (sin datos de prod): $EMPTY_DUMP"
echo "$EMPTY_DUMP"
