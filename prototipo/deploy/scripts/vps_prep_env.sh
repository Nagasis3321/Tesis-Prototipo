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
  -f prototipo/deploy/docker-compose.yml \
  -f prototipo/deploy/docker-compose.vps.yml \
  -f prototipo/deploy/docker-compose.npm.yml \
  config --services
