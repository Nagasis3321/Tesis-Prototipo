#!/bin/bash
# Pull + env + rebuild de todos los contenedores de producción (NPM/Hostinger).
set -euo pipefail
cd /home/isaac/Tesis-Prototipo

# Perfil opcional del host (KVM8 / Nginx): prototipo/deploy/.vps_profile
if [[ -f prototipo/deploy/.vps_profile ]]; then
  # shellcheck disable=SC1091
  source prototipo/deploy/.vps_profile
  echo "=== .vps_profile cargado (KVM8=${TESIS_COMPOSE_KVM8:-0} HOST_NGINX=${TESIS_COMPOSE_HOST_NGINX:-0}) ==="
fi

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
)
# NPM (proxy Docker) vs Nginx en el host (KVM8 limpio).
if [[ "${TESIS_COMPOSE_HOST_NGINX:-0}" == "1" ]]; then
  echo "=== proxy: Nginx host (sin docker-compose.npm.yml) ==="
else
  COMPOSE+=(-f prototipo/deploy/docker-compose.npm.yml)
  echo "=== proxy: NPM (docker-compose.npm.yml) ==="
fi
# Overlay KVM8 (24g/6.5CPU, Redis 768mb, cupo 4): solo con TESIS_COMPOSE_KVM8=1
if [[ "${TESIS_COMPOSE_KVM8:-0}" == "1" ]]; then
  COMPOSE+=(-f prototipo/deploy/docker-compose.kvm8.yml)
  if [[ "${TESIS_COMPOSE_HOST_NGINX:-0}" == "1" ]]; then
    COMPOSE+=(-f prototipo/deploy/docker-compose.kvm8-nginx.yml)
  fi
  echo "=== perfil KVM8 ON (TESIS_COMPOSE_KVM8=1) ==="
else
  echo "=== perfil base (sin kvm8.yml; export TESIS_COMPOSE_KVM8=1 cuando tengas KVM8) ==="
fi
# Overlay admin (workers LL/summ + cgroups Admin v2): TESIS_COMPOSE_ADMIN=1
if [[ "${TESIS_COMPOSE_ADMIN:-0}" == "1" ]]; then
  COMPOSE+=(-f prototipo/deploy/docker-compose.admin.yml)
  echo "=== perfil ADMIN ON (TESIS_COMPOSE_ADMIN=1) ==="
fi
# Overlay observability (Alloy → Loki + Grafana 127.0.0.1): TESIS_COMPOSE_OBS=1
if [[ "${TESIS_COMPOSE_OBS:-0}" == "1" ]]; then
  COMPOSE+=(-f prototipo/deploy/docker-compose.observability.yml)
  echo "=== perfil OBS ON (TESIS_COMPOSE_OBS=1 · Loki:3100 Grafana:3000 localhost) ==="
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
