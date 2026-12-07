#!/bin/bash
# Primer up en KVM8 sin git pull (overlays locales aún no están en origin).
set -euo pipefail
cd /home/isaac/Tesis-Prototipo

if [[ -f prototipo/deploy/.vps_profile ]]; then
  # shellcheck disable=SC1091
  source prototipo/deploy/.vps_profile
fi

echo "=== env ==="
bash prototipo/deploy/scripts/vps_prep_env.sh

ENV_FILE=prototipo/.env
COMPOSE=(
  docker compose
  --env-file "$ENV_FILE"
  -f prototipo/deploy/docker-compose.yml
  -f prototipo/deploy/docker-compose.vps.yml
  -f prototipo/deploy/docker-compose.kvm8.yml
  -f prototipo/deploy/docker-compose.kvm8-nginx.yml
)

echo "=== compose knobs ==="
"${COMPOSE[@]}" config | grep -E 'TESIS_COMPARE_MAX_INFLIGHT|TESIS_TORCH_NUM_THREADS|TESIS_ANSWER_CACHE|PROTOTIPO_RAGAS_SYNC|MALLOC_ARENA_MAX|8080|8000' || true

echo "=== up --build ==="
"${COMPOSE[@]}" up -d --build --remove-orphans
"${COMPOSE[@]}" ps

echo "=== health ==="
for i in $(seq 1 20); do
  if curl -fsS http://127.0.0.1:8000/v1/health; then
    echo
    break
  fi
  echo "health retry $i"
  sleep 9
done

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
