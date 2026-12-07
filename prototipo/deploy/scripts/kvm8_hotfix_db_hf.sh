#!/bin/bash
# Hotfix rápido KVM8: quitar bind HF parcial + pin sqlalchemy/psycopg2 en runtime.
set -euo pipefail
cd /home/isaac/Tesis-Prototipo
COMPOSE=(
  docker compose
  --env-file prototipo/.env
  -f prototipo/deploy/docker-compose.yml
  -f prototipo/deploy/docker-compose.vps.yml
  -f prototipo/deploy/docker-compose.kvm8.yml
  -f prototipo/deploy/docker-compose.kvm8-nginx.yml
)

echo "=== pausar migrate HF incompleto ==="
pkill -f kvm8_migrate_hf || true
pkill -f "tar czf - -C /home/isaac/Tesis-Prototipo .hf-cache" || true
sleep 2
if [[ -d .hf-cache ]]; then
  mv .hf-cache ".hf-cache.partial.$(date +%Y%m%d%H%M%S)" || true
fi

echo "=== overlay sin bind HF (pesos baked de la imagen) ==="
cat > prototipo/deploy/docker-compose.kvm8-nginx.yml <<'YAML'
# KVM8 + Nginx host. Sin bind .hf-cache hasta migrate completa.
services:
  api:
    container_name: tesis-api
    ports: !override
      - "127.0.0.1:8000:8000"

  postgres:
    container_name: tesis-postgres
    ports: !override
      - "127.0.0.1:5433:5432"

  redis:
    container_name: tesis-redis
    ports: !reset []

  web:
    container_name: tesis-web
    ports: !override
      - "127.0.0.1:8080:80"
YAML
chown isaac:isaac prototipo/deploy/docker-compose.kvm8-nginx.yml

echo "=== recrear api (misma imagen, sin mount HF) ==="
"${COMPOSE[@]}" up -d --force-recreate api
sleep 8

echo "=== pin sqlalchemy/psycopg2 en el contenedor ==="
docker exec tesis-api pip install --no-cache-dir --force-reinstall \
  "sqlalchemy==2.0.43" "psycopg2-binary==2.9.10"
docker restart tesis-api

echo "=== health loop ==="
for i in $(seq 1 40); do
  if curl -fsS http://127.0.0.1:8000/v1/health >/tmp/h.json 2>/dev/null; then
    python3 - <<'PY'
import json
h=json.load(open("/tmp/h.json"))
w=h.get("warmup") or {}
print("ok", h.get("ok"), "db_ok", h.get("db_ok"), "redis_ok", h.get("redis_ok"))
print("models", w.get("models"), "ok", w.get("models_ok"), "skip", w.get("models_skip"))
print("stack", w.get("stack"), "q", w.get("questions"), "error", w.get("error"))
PY
    DB=$(python3 -c 'import json;print(json.load(open("/tmp/h.json")).get("db_ok"))')
    MODELS=$(python3 -c 'import json;print((json.load(open("/tmp/h.json")).get("warmup") or {}).get("models"))')
    if [[ "$DB" == "True" && "$MODELS" == "ready" ]]; then
      echo HOTFIX_OK
      break
    fi
  fi
  echo "retry $i"
  sleep 6
done

echo "=== nginx ==="
curl -fsS -o /dev/null -w "health=%{http_code} root=%{http_code}\n" http://127.0.0.1/v1/health
"${COMPOSE[@]}" ps
