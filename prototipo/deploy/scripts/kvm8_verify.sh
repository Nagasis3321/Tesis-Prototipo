#!/bin/bash
set -euo pipefail
curl -fsS http://127.0.0.1:8000/v1/health >/tmp/h.json
python3 - <<'PY'
import json
h=json.load(open("/tmp/h.json"))
w=h.get("warmup") or {}
print("ok", h.get("ok"), "db_ok", h.get("db_ok"), "redis_ok", h.get("redis_ok"))
print("models", w.get("models"), w.get("models_ok"))
print("skip", w.get("models_skip"))
print("questions", w.get("questions"))
print("release", h.get("release"))
assert h.get("ok") and h.get("db_ok") and h.get("redis_ok")
assert w.get("models") == "ready"
assert not w.get("models_skip")
print("VERIFY_PASS")
PY
echo "=== knobs ==="
docker exec tesis-api printenv | grep -E 'TESIS_COMPARE|TESIS_TORCH|TESIS_ANSWER|TESIS_S4|TESIS_S5|RAGAS_SYNC|MALLOC|HARDWARE' | sort
echo "=== ports ==="
ss -tlnp | grep -E ':80|:443|:22|:8000|:8080' || true
echo "=== nginx ==="
curl -fsS -o /dev/null -w "health=%{http_code} root=%{http_code}\n" http://127.0.0.1/v1/health
ufw status | head -8
