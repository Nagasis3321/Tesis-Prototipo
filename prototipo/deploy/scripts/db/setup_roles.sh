#!/usr/bin/env bash
# Crea rol de solo lectura + archivo de acceso local (no versionar).
set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck disable=SC1091
source "$SCRIPT_DIR/common.sh"

require_container "$PG_CONTAINER"

RO_USER="${RO_USER:-tesis_ro}"
RO_PASS="${RO_PASS:-$(python3 -c 'import secrets; print(secrets.token_urlsafe(18))')}"

log "Configurando rol $RO_USER (SELECT only)"

docker exec -i "$PG_CONTAINER" psql -U "$PG_USER" -d "$PG_DB" <<SQL
DO \$\$
BEGIN
  IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = '${RO_USER}') THEN
    CREATE ROLE ${RO_USER} LOGIN PASSWORD '${RO_PASS}';
  ELSE
    ALTER ROLE ${RO_USER} WITH LOGIN PASSWORD '${RO_PASS}';
  END IF;
END
\$\$;

GRANT CONNECT ON DATABASE ${PG_DB} TO ${RO_USER};
GRANT USAGE ON SCHEMA public TO ${RO_USER};
GRANT SELECT ON ALL TABLES IN SCHEMA public TO ${RO_USER};
GRANT SELECT ON ALL SEQUENCES IN SCHEMA public TO ${RO_USER};
ALTER DEFAULT PRIVILEGES FOR ROLE ${PG_USER} IN SCHEMA public
  GRANT SELECT ON TABLES TO ${RO_USER};
ALTER DEFAULT PRIVILEGES FOR ROLE ${PG_USER} IN SCHEMA public
  GRANT SELECT ON SEQUENCES TO ${RO_USER};
SQL

umask 077
cat > "$SECRETS_FILE" <<EOF
# Generado por setup_roles.sh — no subir a Git ni WhatsApp
# Túnel: ssh -L 5433:127.0.0.1:5433 isaac@72.61.47.236

PG_HOST=127.0.0.1
PG_PORT=5433
PG_DB=${PG_DB}

# Escritura (app + cambios manuales)
PG_RW_USER=${PG_USER}
PG_RW_PASSWORD=tesis

# Solo lectura (DBeaver diario)
PG_RO_USER=${RO_USER}
PG_RO_PASSWORD=${RO_PASS}

TRAFFIC_TRACES_THRESHOLD=${TRAFFIC_TRACES_THRESHOLD}
TRAFFIC_PARTICIPANTS_THRESHOLD=${TRAFFIC_PARTICIPANTS_THRESHOLD}
BACKUP_EVERY_DAYS=${BACKUP_EVERY_DAYS}
RETENTION_DAYS=${RETENTION_DAYS}
EOF
chmod 600 "$SECRETS_FILE"

log "Roles OK. Credenciales en $SECRETS_FILE"
echo "$SECRETS_FILE"
