#!/bin/bash
# Instala Nginx Proxy Manager en KVM8 y pasa ElMisio a la red publica (sin Nginx host).
set -euo pipefail

NPM_DIR=/home/isaac/infraestructura/npm
REPO=/home/isaac/Tesis-Prototipo

echo "=== parar Nginx del host (libera :80/:443) ==="
systemctl stop nginx || true
systemctl disable nginx || true

echo "=== UFW: abrir panel NPM :81 ==="
ufw allow 81/tcp comment 'Nginx Proxy Manager admin' || true
ufw status | head -12

echo "=== levantar NPM ==="
mkdir -p "$NPM_DIR/data" "$NPM_DIR/letsencrypt"
chown -R isaac:isaac /home/isaac/infraestructura
if [[ -f /tmp/npm-docker-compose.yml ]]; then
  install -m 644 -o isaac -g isaac /tmp/npm-docker-compose.yml "$NPM_DIR/docker-compose.yml"
fi
cd "$NPM_DIR"
docker compose up -d
docker network ls | grep infraestructura_red-publica
sleep 5
docker ps --filter name=nginx-proxy-manager --format 'table {{.Names}}\t{{.Status}}\t{{.Ports}}'

echo "=== perfil VPS: NPM + KVM8 (sin HOST_NGINX) ==="
cat >"$REPO/prototipo/deploy/.vps_profile" <<'EOF'
export TESIS_COMPOSE_KVM8=1
export TESIS_COMPOSE_HOST_NGINX=0
EOF
chown isaac:isaac "$REPO/prototipo/deploy/.vps_profile"

echo "=== recrear stack tesis con docker-compose.npm.yml ==="
cd "$REPO"
# shellcheck disable=SC1091
source prototipo/deploy/.vps_profile
bash prototipo/deploy/scripts/vps_prep_env.sh
ENV_FILE=prototipo/.env
COMPOSE=(
  docker compose
  --env-file "$ENV_FILE"
  -f prototipo/deploy/docker-compose.yml
  -f prototipo/deploy/docker-compose.vps.yml
  -f prototipo/deploy/docker-compose.npm.yml
  -f prototipo/deploy/docker-compose.kvm8.yml
)
"${COMPOSE[@]}" up -d --remove-orphans
"${COMPOSE[@]}" ps

echo "=== hotfix sqlalchemy (hasta rebuild con pin) ==="
sleep 8
docker exec tesis-api pip install --no-cache-dir --force-reinstall \
  "sqlalchemy==2.0.43" "psycopg2-binary==2.9.10" >/tmp/pip_hotfix.log 2>&1 || true
docker restart tesis-api
sleep 12

echo "=== health ==="
for i in $(seq 1 20); do
  if curl -fsS http://127.0.0.1:8000/v1/health >/tmp/h.json 2>/dev/null; then
    python3 -c 'import json;h=json.load(open("/tmp/h.json"));print("db_ok",h.get("db_ok"),"ok",h.get("ok"))'
    break
  fi
  sleep 5
done

echo
echo "NPM_ADMIN=http://189.24.33.28:81"
echo "NPM_DEFAULT_USER=admin@example.com"
echo "NPM_DEFAULT_PASS=changeme"
echo "INSTALL_NPM_OK"
