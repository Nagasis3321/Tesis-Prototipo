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

ENV_FILE=prototipo/.env
COMPOSE=(
  docker compose
  --env-file "$ENV_FILE"
  -f prototipo/deploy/docker-compose.yml
  -f prototipo/deploy/docker-compose.vps.yml
  -f prototipo/deploy/docker-compose.npm.yml
)
# Overlay KVM8 (24g/6.5CPU, Redis 768mb, cupo 4): solo con TESIS_COMPOSE_KVM8=1
# cuando ya esté el plan KVM8. En VPS chico deja el perfil base.
if [[ "${TESIS_COMPOSE_KVM8:-0}" == "1" ]]; then
  COMPOSE+=(-f prototipo/deploy/docker-compose.kvm8.yml)
  echo "=== perfil KVM8 ON (TESIS_COMPOSE_KVM8=1) ==="
else
  echo "=== perfil base (sin kvm8.yml; export TESIS_COMPOSE_KVM8=1 cuando tengas KVM8) ==="
fi

echo "=== docker compose config (knobs) ==="
"${COMPOSE[@]}" config | grep -E 'TESIS_COMPARE_MAX_INFLIGHT|TESIS_TORCH_NUM_THREADS|TESIS_ANSWER_CACHE|PROTOTIPO_RAGAS_SYNC|MALLOC_ARENA_MAX' || true

echo "=== docker compose up --build ==="
"${COMPOSE[@]}" up -d --build --remove-orphans

echo "=== ps ==="
"${COMPOSE[@]}" ps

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
