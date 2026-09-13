#!/bin/bash
# Pull + env + rebuild de todos los contenedores de producción (NPM/Hostinger).
set -euo pipefail
cd /home/isaac/Tesis-Prototipo

echo "=== git ==="
git fetch origin
git checkout main
git pull --ff-only origin main
git log -1 --oneline

echo "=== env ==="
bash prototipo/deploy/scripts/vps_prep_env.sh

echo "=== docker compose up --build ==="
docker compose \
  -f prototipo/deploy/docker-compose.yml \
  -f prototipo/deploy/docker-compose.vps.yml \
  -f prototipo/deploy/docker-compose.npm.yml \
  up -d --build --remove-orphans

echo "=== ps ==="
docker compose \
  -f prototipo/deploy/docker-compose.yml \
  -f prototipo/deploy/docker-compose.vps.yml \
  -f prototipo/deploy/docker-compose.npm.yml \
  ps

echo "=== health ==="
for i in 1 2 3 4 5 6 7 8 9 10; do
  if curl -fsS http://127.0.0.1:8000/v1/health; then
    echo
    break
  fi
  echo "health retry $i"
  sleep 6
done

echo
echo "=== runtime (recorta missing) ==="
python3 - <<'PY'
import json, urllib.request
raw = urllib.request.urlopen("http://127.0.0.1:8000/v1/health", timeout=30).read()
health = json.loads(raw)
print("health", json.dumps(health, ensure_ascii=False))
assert health.get("ok") is True
assert health.get("db_ok") is True
assert health.get("redis_ok") is True
print("HEALTH_PASS")
PY
