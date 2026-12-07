#!/bin/bash
set -euo pipefail
echo "=== host ==="
nproc
free -h | head -2
uptime
echo "=== compose limits ==="
docker inspect tesis-api --format 'NanoCpus={{.HostConfig.NanoCpus}} Memory={{.HostConfig.Memory}} Cpus={{.HostConfig.NanoCpus}}'
docker inspect tesis-api --format '{{json .HostConfig.Resources}}' | python3 -m json.tool | head -40
echo "=== docker stats ==="
docker stats --no-stream
echo "=== env ==="
docker exec tesis-api printenv | grep -E '^(TESIS_|OMP_|MALLOC_|PROTOTIPO_RAGAS)' | sort
echo "=== health ==="
curl -fsS http://127.0.0.1:8000/v1/health -o /home/isaac/h.json
python3 - <<'PY'
import json
h=json.load(open("/home/isaac/h.json"))
w=h.get("warmup") or {}
print("ok",h.get("ok"),"db",h.get("db_ok"),"redis",h.get("redis_ok"),"hit_rate",h.get("cache_hit_rate"))
print("models_ok",w.get("models_ok"))
print("models_skip",w.get("models_skip"))
print("ragas_sweep",(h.get("ragas_sweep") or {}).get("state"))
PY
