#!/bin/bash
# Bootstrap Hostinger KVM8 (Debian 13) para ElMisio / Tesis-Prototipo.
# Uso (como root): bash kvm8_bootstrap.sh
set -euo pipefail

export DEBIAN_FRONTEND=noninteractive
PUBKEY_FILE="${PUBKEY_FILE:-/root/id_ed25519_kvm8.pub}"
REPO_URL="${REPO_URL:-https://github.com/Nagasis3321/Tesis-Prototipo.git}"
APP_DIR="${APP_DIR:-/home/isaac/Tesis-Prototipo}"
DOMAIN="${DOMAIN:-tesis.ibstudiosoluciones.cloud}"

echo "=== 1) paquetes base ==="
apt-get update -y
apt-get install -y \
  ca-certificates curl gnupg git ufw fail2ban unattended-upgrades \
  nginx apache2-utils htop jq rsync openssl

echo "=== 2) usuario isaac (sudo, sin password login) ==="
if ! id isaac >/dev/null 2>&1; then
  adduser --disabled-password --gecos "Isaac Tesis" isaac
fi
usermod -aG sudo,docker isaac 2>/dev/null || usermod -aG sudo isaac
echo "isaac ALL=(ALL) NOPASSWD:ALL" >/etc/sudoers.d/isaac
chmod 440 /etc/sudoers.d/isaac
install -d -m 700 -o isaac -g isaac /home/isaac/.ssh
if [[ -f "$PUBKEY_FILE" ]]; then
  install -m 600 -o isaac -g isaac "$PUBKEY_FILE" /home/isaac/.ssh/authorized_keys
  # root también conserva la misma clave
  mkdir -p /root/.ssh
  touch /root/.ssh/authorized_keys
  grep -qxF "$(cat "$PUBKEY_FILE")" /root/.ssh/authorized_keys \
    || cat "$PUBKEY_FILE" >>/root/.ssh/authorized_keys
  chmod 600 /root/.ssh/authorized_keys
fi

echo "=== 3) endurecer SSH ==="
SSHD=/etc/ssh/sshd_config
cp -a "$SSHD" "${SSHD}.bak.$(date +%Y%m%d%H%M%S)"
# Solo clave; root solo con key; sin passwords vacías
sed -i -E \
  -e 's/^#?PasswordAuthentication.*/PasswordAuthentication no/' \
  -e 's/^#?KbdInteractiveAuthentication.*/KbdInteractiveAuthentication no/' \
  -e 's/^#?ChallengeResponseAuthentication.*/ChallengeResponseAuthentication no/' \
  -e 's/^#?PermitEmptyPasswords.*/PermitEmptyPasswords no/' \
  -e 's/^#?PubkeyAuthentication.*/PubkeyAuthentication yes/' \
  -e 's/^#?PermitRootLogin.*/PermitRootLogin prohibit-password/' \
  "$SSHD"
grep -q '^AllowUsers' "$SSHD" || echo 'AllowUsers root isaac' >>"$SSHD"
# Debian 13: sshd o ssh.service
if systemctl list-unit-files | grep -q '^ssh.service'; then
  systemctl reload ssh || systemctl restart ssh
else
  systemctl reload sshd || systemctl restart sshd
fi

echo "=== 4) firewall UFW ==="
ufw --force reset
ufw default deny incoming
ufw default allow outgoing
ufw allow OpenSSH
ufw allow 80/tcp
ufw allow 443/tcp
ufw --force enable
ufw status verbose

echo "=== 5) fail2ban ==="
cat >/etc/fail2ban/jail.local <<'EOF'
[DEFAULT]
bantime = 1h
findtime = 10m
maxretry = 5
backend = systemd

[sshd]
enabled = true
port = ssh
filter = sshd
maxretry = 4
EOF
systemctl enable --now fail2ban
fail2ban-client status sshd || true

echo "=== 6) actualizaciones automáticas de seguridad ==="
cat >/etc/apt/apt.conf.d/20auto-upgrades <<'EOF'
APT::Periodic::Update-Package-Lists "1";
APT::Periodic::Unattended-Upgrade "1";
EOF

echo "=== 7) sysctl / Docker limpio ==="
# Menos swap thrash; syn cookies; forward para docker
cat >/etc/sysctl.d/99-tesis-kvm8.conf <<'EOF'
net.ipv4.tcp_syncookies=1
net.ipv4.conf.all.rp_filter=1
net.ipv4.conf.default.rp_filter=1
net.ipv4.conf.all.accept_redirects=0
net.ipv4.conf.default.accept_redirects=0
net.ipv4.conf.all.send_redirects=0
fs.file-max=2097152
vm.swappiness=10
EOF
sysctl --system >/dev/null

# Swap 4G por seguridad (OOM de build Docker)
if [[ ! -f /swapfile ]]; then
  fallocate -l 4G /swapfile || dd if=/dev/zero of=/swapfile bs=1M count=4096
  chmod 600 /swapfile
  mkswap /swapfile
  swapon /swapfile
  grep -q '/swapfile' /etc/fstab || echo '/swapfile none swap sw 0 0' >>/etc/fstab
fi

# Docker log rotation + live-restore
mkdir -p /etc/docker
cat >/etc/docker/daemon.json <<'EOF'
{
  "log-driver": "json-file",
  "log-opts": { "max-size": "20m", "max-file": "5" },
  "live-restore": true,
  "default-address-pools": [
    { "base": "172.30.0.0/16", "size": 24 }
  ]
}
EOF
systemctl enable --now docker
systemctl restart docker
usermod -aG docker isaac

echo "=== 8) clonar / actualizar repo ==="
install -d -o isaac -g isaac /home/isaac
if [[ ! -d "$APP_DIR/.git" ]]; then
  sudo -u isaac git clone "$REPO_URL" "$APP_DIR"
else
  sudo -u isaac git -C "$APP_DIR" fetch origin
  sudo -u isaac git -C "$APP_DIR" checkout main
  sudo -u isaac git -C "$APP_DIR" pull --ff-only origin main
fi

echo "=== 9) Nginx reverse proxy (host) ==="
# API/web escuchan solo en localhost; Nginx publica 80.
cat >/etc/nginx/sites-available/tesis <<EOF
# ElMisio / Tesis — KVM8
limit_req_zone \$binary_remote_addr zone=tesis_api:10m rate=10r/s;

upstream tesis_web {
    server 127.0.0.1:8080;
    keepalive 16;
}
upstream tesis_api {
    server 127.0.0.1:8000;
    keepalive 32;
}

server {
    listen 80 default_server;
    listen [::]:80 default_server;
    server_name ${DOMAIN} ${DOMAIN%%.*} 189.24.33.28 _;

    client_max_body_size 20m;

    # Front Angular
    location / {
        proxy_pass http://tesis_web;
        proxy_http_version 1.1;
        proxy_set_header Host \$host;
        proxy_set_header X-Real-IP \$remote_addr;
        proxy_set_header X-Forwarded-For \$proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto \$scheme;
    }

    # API FastAPI (+ SSE compare/stream)
    location /api/ {
        limit_req zone=tesis_api burst=30 nodelay;
        proxy_pass http://tesis_api/;
        proxy_http_version 1.1;
        proxy_set_header Host \$host;
        proxy_set_header X-Real-IP \$remote_addr;
        proxy_set_header X-Forwarded-For \$proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto \$scheme;
        proxy_set_header Connection "";
        proxy_buffering off;
        proxy_cache off;
        proxy_read_timeout 600s;
        proxy_send_timeout 600s;
    }

    # Health directo (monitoreo)
    location = /v1/health {
        proxy_pass http://tesis_api/v1/health;
        proxy_http_version 1.1;
        proxy_set_header Host \$host;
    }
}
EOF
ln -sfn /etc/nginx/sites-available/tesis /etc/nginx/sites-enabled/tesis
rm -f /etc/nginx/sites-enabled/default
nginx -t
systemctl enable --now nginx
systemctl reload nginx

echo "=== 10) perfil VPS (KVM8 + Nginx host) ==="
# vps_update.sh lee este archivo si existe (no versionado en git).
cat >"$APP_DIR/prototipo/deploy/.vps_profile" <<'EOF'
# Generado por kvm8_bootstrap.sh — Hostinger KVM8 + Nginx en el host
export TESIS_COMPOSE_KVM8=1
export TESIS_COMPOSE_HOST_NGINX=1
EOF
chown isaac:isaac "$APP_DIR/prototipo/deploy/.vps_profile"
chmod 644 "$APP_DIR/prototipo/deploy/.vps_profile"

echo "=== DONE bootstrap ==="
echo "Siguiente: copiar prototipo/.env y: sudo -u isaac bash ~/Tesis-Prototipo/prototipo/deploy/scripts/vps_update.sh"
hostname
ip -4 addr show | grep -oP 'inet \K[\d.]+' | head -5
docker --version
nginx -v 2>&1
ufw status | head -10
