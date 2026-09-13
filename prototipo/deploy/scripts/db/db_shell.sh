#!/usr/bin/env bash
# Abre psql en el contenedor.
#   db_shell.sh          → escritura (tesis)
#   db_shell.sh ro       → solo lectura (tesis_ro)
set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck disable=SC1091
source "$SCRIPT_DIR/common.sh"

MODE="${1:-rw}"
require_container "$PG_CONTAINER"

if [[ "$MODE" == "ro" ]]; then
  if [[ -z "${PG_RO_USER:-}" || -z "${PG_RO_PASSWORD:-}" ]]; then
    echo "Falta $SECRETS_FILE. Corré primero: $SCRIPT_DIR/setup_roles.sh"
    exit 1
  fi
  echo "Conectando SOLO LECTURA como $PG_RO_USER ..."
  exec docker exec -e PGPASSWORD="$PG_RO_PASSWORD" -it "$PG_CONTAINER" \
    psql -U "$PG_RO_USER" -d "$PG_DB"
fi

echo "Conectando ESCRITURA como $PG_USER ..."
exec docker exec -it "$PG_CONTAINER" psql -U "$PG_USER" -d "$PG_DB"
