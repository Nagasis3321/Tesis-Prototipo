#!/usr/bin/env bash
set -euo pipefail
cd /home/isaac/Tesis-Prototipo
# shellcheck disable=SC1091
source prototipo/deploy/.vps_profile
COMPOSE=(
  docker compose
  --env-file prototipo/.env
  -f prototipo/deploy/docker-compose.yml
  -f prototipo/deploy/docker-compose.vps.yml
  -f prototipo/deploy/docker-compose.npm.yml
  -f prototipo/deploy/docker-compose.kvm8.yml
  -f prototipo/deploy/docker-compose.admin.yml
)
"${COMPOSE[@]}" up -d api web
for i in 1 2 3 4 5 6 7 8 9 10 11 12 13 14 15; do
  st="$(docker inspect tesis-api --format '{{.State.Health.Status}}' 2>/dev/null || echo missing)"
  echo "health=${st} try=${i}"
  if [[ "${st}" == "healthy" ]]; then
    break
  fi
  if [[ "${st}" == "unhealthy" ]]; then
    docker logs tesis-api --tail 50
    exit 1
  fi
  sleep 8
done
python3 prototipo/deploy/scripts/_verify_admin_views_kvm8.py
docker volume ls | grep admin || true
