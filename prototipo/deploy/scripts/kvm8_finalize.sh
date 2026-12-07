#!/bin/bash
set -euo pipefail

echo "=== borrar clave migrate temporal ==="
rm -f /root/migrate_old_key /home/isaac/.ssh/migrate_old_key
shred -u /root/id_ed25519_kvm8.pub 2>/dev/null || rm -f /root/id_ed25519_kvm8.pub

echo "=== retomar HF migrate a .hf-cache (sin montar aún) ==="
mkdir -p /home/isaac/Tesis-Prototipo/.hf-cache
chown -R isaac:isaac /home/isaac/Tesis-Prototipo/.hf-cache
# Si quedó partial, no mezclar: migrate limpia a destino fresco.
: > /home/isaac/hf_migrate.log
chown isaac:isaac /home/isaac/hf_migrate.log
# Necesitamos de nuevo la clave — si ya se borró, skip migrate
if [[ -f /home/isaac/.ssh/migrate_old_key ]]; then
  sudo -u isaac bash <<'EOS'
export LOG=/home/isaac/hf_migrate.log
nohup bash /home/isaac/Tesis-Prototipo/prototipo/deploy/scripts/kvm8_migrate_hf.sh >>/home/isaac/hf_migrate.log 2>&1 &
echo HF_BG=$!
EOS
else
  echo "SKIP_HF_MIGRATE (sin migrate_old_key; pesos baked OK)"
fi

echo "=== verificación seguridad ==="
echo -n "PasswordAuthentication: "; grep -E '^PasswordAuthentication' /etc/ssh/sshd_config
echo -n "PermitRootLogin: "; grep -E '^PermitRootLogin' /etc/ssh/sshd_config
echo -n "AllowUsers: "; grep -E '^AllowUsers' /etc/ssh/sshd_config
ufw status | head -8
fail2ban-client status sshd | head -12
systemctl is-active nginx docker fail2ban ufw ssh

echo "=== knobs runtime ==="
docker exec tesis-api python - <<'PY'
import os
keys = [
  "TESIS_COMPARE_MAX_INFLIGHT","TESIS_TORCH_NUM_THREADS","TESIS_TORCH_HEAVY_THREADS",
  "TESIS_ANSWER_CACHE","TESIS_S4_CACHE","TESIS_S5_CACHE","PROTOTIPO_RAGAS_SYNC",
  "MALLOC_ARENA_MAX","TESIS_HARDWARE_LABEL",
]
for k in keys:
    print(f"{k}={os.getenv(k)}")
PY

echo "=== health final ==="
curl -fsS http://127.0.0.1:8000/v1/health | python3 - <<'PY'
import sys,json
h=json.load(sys.stdin)
w=h.get("warmup") or {}
print("ok", h.get("ok"), "db_ok", h.get("db_ok"), "redis_ok", h.get("redis_ok"))
print("models", w.get("models"), w.get("models_ok"))
print("release", h.get("release"), "ragas", h.get("ragas_engine"))
assert h.get("ok") and h.get("db_ok") and h.get("redis_ok")
assert w.get("models") == "ready"
assert not w.get("models_skip")
print("VERIFY_PASS")
PY

curl -fsS -o /dev/null -w "nginx_health=%{http_code}\n" http://127.0.0.1/v1/health
curl -fsS -o /dev/null -w "nginx_root=%{http_code}\n" http://127.0.0.1/
echo FINALIZE_OK
