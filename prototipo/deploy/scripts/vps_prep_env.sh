#!/bin/bash
# Completa prototipo/.env en el VPS sin imprimir secretos ni pisar valores reales.
set -euo pipefail
cd /home/isaac/Tesis-Prototipo

EXAMPLE=prototipo/.env.example
FILE=prototipo/.env

if [ ! -f "$EXAMPLE" ]; then
  echo "FAIL: falta $EXAMPLE" >&2
  exit 1
fi

if [ ! -f "$FILE" ]; then
  cp "$EXAMPLE" "$FILE"
fi

while IFS= read -r line || [ -n "$line" ]; do
  case "$line" in
    [A-Z]*)
      key="${line%%=*}"
      if [ -n "$key" ] && ! grep -qE "^${key}=" "$FILE"; then
        printf '%s\n' "$line" >> "$FILE"
      fi
      ;;
  esac
done < "$EXAMPLE"

python3 - <<'PY'
from pathlib import Path
import re
import secrets

path = Path("prototipo/.env")
text = path.read_text(encoding="utf-8")

def get(key: str) -> str:
    match = re.search(rf"^{re.escape(key)}=(.*)$", text, re.M)
    return (match.group(1).strip() if match else "")

def set_key(key: str, value: str) -> None:
    global text
    pattern = re.compile(rf"^{re.escape(key)}=.*$", re.M)
    line = f"{key}={value}"
    if pattern.search(text):
        text = pattern.sub(line, text, count=1)
    else:
        if not text.endswith("\n"):
            text += "\n"
        text += line + "\n"

jwt = get("TESIS_JWT_SECRET")
if (not jwt) or jwt.startswith("cambiar"):
    set_key("TESIS_JWT_SECRET", secrets.token_hex(32))

password = get("TESIS_ADMIN_PASSWORD")
if (not password) or password.startswith("cambiar"):
    set_key("TESIS_ADMIN_PASSWORD", secrets.token_urlsafe(16))

if not get("TESIS_ADMIN_USER"):
    set_key("TESIS_ADMIN_USER", "admin")

if not get("PROTOTIPO_RELEASE"):
    set_key("PROTOTIPO_RELEASE", "1.1")

if not get("PROTOTIPO_RAGAS_ENGINE"):
    set_key("PROTOTIPO_RAGAS_ENGINE", "llm")

# Capacidad: defaults conservadores para VPS actual (2 vCPU).
# En KVM8: subir TESIS_COMPARE_MAX_INFLIGHT / HEAVY_THREADS a mano o con TESIS_COMPOSE_KVM8=1.
defaults = {
    "TESIS_TORCH_NUM_THREADS": "2",
    "TESIS_TORCH_HEAVY_THREADS": "2",
    "TESIS_LLMLINGUA2_MAX_BATCH": "2",
    "OMP_NUM_THREADS": "2",
    "TESIS_COMPARE_MAX_INFLIGHT": "2",
    "PROTOTIPO_RAGAS_SYNC": "0",
    "TESIS_STREAM_CHUNK_PAUSE_S": "0",
    "TESIS_ANSWER_CACHE": "0",
    "TESIS_S4_CACHE": "1",
    "TESIS_S5_CACHE": "1",
    "MALLOC_ARENA_MAX": "2",
    "TESIS_HARDWARE_LABEL": "Hostinger VPS",
}
for key, value in defaults.items():
    if not get(key):
        set_key(key, value)

seed = get("TESIS_LAB_SEED").strip().lower()
if seed == "demo":
    set_key("TESIS_LAB_SEED", "")

path.write_text(text, encoding="utf-8")
PY

chmod 600 "$FILE"
echo ENV_READY
grep -E '^[A-Z_]+=' "$FILE" | sed 's/=.*/=***hidden***/'

echo ---SERVICES---
docker compose \
  --env-file "$FILE" \
  -f prototipo/deploy/docker-compose.yml \
  -f prototipo/deploy/docker-compose.vps.yml \
  -f prototipo/deploy/docker-compose.npm.yml \
  -f prototipo/deploy/docker-compose.kvm8.yml \
  config --services
