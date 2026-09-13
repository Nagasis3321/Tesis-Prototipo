#!/bin/bash
set -euo pipefail
cd /home/isaac/Tesis-Prototipo

if [ ! -f prototipo/.env ]; then
  cp prototipo/.env.example prototipo/.env
  JWT=$(python3 -c "import secrets; print(secrets.token_hex(32))")
  PASS=$(python3 -c "import secrets; print(secrets.token_urlsafe(16))")
  sed -i "s|^TESIS_JWT_SECRET=.*|TESIS_JWT_SECRET=${JWT}|" prototipo/.env
  sed -i "s|^TESIS_ADMIN_PASSWORD=.*|TESIS_ADMIN_PASSWORD=${PASS}|" prototipo/.env
fi
chmod 600 prototipo/.env
echo ENV_READY
grep -E '^[A-Z_]+=' prototipo/.env | sed 's/=.*/=***hidden***/'

echo ---SERVICES---
docker compose \
  -f prototipo/deploy/docker-compose.yml \
  -f prototipo/deploy/docker-compose.npm.yml \
  config --services
