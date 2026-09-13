#!/usr/bin/env bash
# Genera guía de ingreso + refresh con credenciales actuales (solo en el VPS).
set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# shellcheck disable=SC1091
source "$SCRIPT_DIR/common.sh"

if [[ ! -f "$SECRETS_FILE" ]]; then
  echo "Falta $SECRETS_FILE — corré setup_roles.sh primero"
  exit 1
fi
# shellcheck disable=SC1090
source "$SECRETS_FILE"

OUT_A="$SECRETS_DIR/ACCESO.md"
OUT_B="/home/isaac/ACCESO-TESIS-LAB.md"
WEB_URL="${WEB_DB_URL:-https://db.tesis.ibstudiosoluciones.cloud}"

umask 077
cat > "$OUT_A" <<EOF
# Acceso laboratorio Tesis — Postgres / refresh

Actualizado: $(date -u +'%Y-%m-%d %H:%M UTC')
VPS: \`isaac@72.61.47.236\`
App: https://tesis.ibstudiosoluciones.cloud

---

## 1) Desde cualquier navegador (recomendado fuera de casa)

URL: ${WEB_URL}

Formulario Adminer:

| Campo | Valor |
|-------|--------|
| Sistema | PostgreSQL |
| Servidor | \`tesis-postgres\` |
| Usuario | \`${PG_RO_USER}\` (ver) o \`${PG_RW_USER}\` (editar) |
| Contraseña | ver abajo |
| Base de datos | \`${PG_DB}\` |

**Solo lectura (día a día)**  
Usuario: \`${PG_RO_USER}\`  
Contraseña: \`${PG_RO_PASSWORD}\`

**Escritura / cambios de datos**  
Usuario: \`${PG_RW_USER}\`  
Contraseña: \`${PG_RW_PASSWORD}\`

Si la URL no abre: en Nginx Proxy Manager → Proxy Host  
Domain: \`db.tesis.ibstudiosoluciones.cloud\`  
Forward: \`tesis-adminer\` puerto \`8080\` · Scheme HTTP · SSL Let’s Encrypt.

DNS: registro A \`db.tesis\` → \`72.61.47.236\`.

---

## 2) DBeaver desde cualquier PC (túnel SSH integrado)

New Connection → PostgreSQL → pestaña **SSH**:

| Campo | Valor |
|-------|--------|
| Use SSH Tunnel | sí |
| Host/IP | \`72.61.47.236\` |
| Port | \`22\` |
| User Name | \`isaac\` |
| Authentication | Public Key (archivo \`id_ed25519_isaac\` o \`id_ed25519_amigo\`) |

Pestaña **Main**:

| Campo | Valor |
|-------|--------|
| Host | \`127.0.0.1\` |
| Port | \`5433\` |
| Database | \`${PG_DB}\` |
| Username | \`${PG_RO_USER}\` o \`${PG_RW_USER}\` |
| Password | la de arriba |

No hace falta dejar una terminal \`ssh -L\` abierta: DBeaver abre el túnel solo.

Alternativa PowerShell (túnel manual):

\`\`\`powershell
ssh -i \$env:USERPROFILE\\.ssh\\id_ed25519_isaac -L 5433:127.0.0.1:5433 isaac@72.61.47.236
\`\`\`

---

## 3) Shell en el VPS

\`\`\`bash
cd ~/Tesis-Prototipo/prototipo/deploy/scripts/db
./db_shell.sh      # escritura
./db_shell.sh ro   # solo lectura
\`\`\`

Credenciales crudas: \`cat ~/.config/tesis-lab/db.env\`

---

## 4) Backups

- Carpeta: \`~/backups/tesis-lab/\`
- Automático: contenedor \`tesis-db-backup\` a las **00:05 America/Sao_Paulo**
  - mucho tráfico el día anterior (≥${TRAFFIC_TRACES_THRESHOLD} traces o ≥${TRAFFIC_PARTICIPANTS_THRESHOLD} participantes) → dump
  - si no, cada **${BACKUP_EVERY_DAYS} días**
- Manual: \`./backup_lab.sh manual\`
- Plantilla vacía: \`tesis_lab_EMPTY_REFRESH.dump\`

---

## 5) Refresh total (BD 100% libre)

\`\`\`bash
cd ~/Tesis-Prototipo/prototipo/deploy/scripts/db
CONFIRM=BORRAR_TODO ./refresh_lab.sh
\`\`\`

Hace backup previo, vacía todas las tablas \`lab_*\`, flush Redis, reinicia API.

Restaurar:

\`\`\`bash
CONFIRM=RESTAURAR ./restore_lab.sh --empty
CONFIRM=RESTAURAR ./restore_lab.sh --latest
CONFIRM=RESTAURAR ./restore_lab.sh /ruta/archivo.dump
\`\`\`

---

## Seguridad

- Postgres **no** está abierto a internet (solo \`127.0.0.1:5433\`).
- Preferí \`${PG_RO_USER}\` para mirar; \`${PG_RW_USER}\` solo para editar.
- Este archivo tiene secretos: \`chmod 600\`. No lo subas a Git ni WhatsApp.
EOF

cp "$OUT_A" "$OUT_B"
chmod 600 "$OUT_A" "$OUT_B"
log "Guía guardada: $OUT_A y $OUT_B"
echo "$OUT_A"
