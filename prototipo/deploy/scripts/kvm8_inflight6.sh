#!/bin/bash
set -euo pipefail
cd /home/isaac/Tesis-Prototipo
python3 - <<'PY'
from pathlib import Path
p = Path("prototipo/.env")
lines = p.read_text(encoding="utf-8").splitlines()
out = []
seen = False
for line in lines:
    if line.startswith("TESIS_COMPARE_MAX_INFLIGHT="):
        out.append("TESIS_COMPARE_MAX_INFLIGHT=6")
        seen = True
    else:
        out.append(line)
if not seen:
    out.append("TESIS_COMPARE_MAX_INFLIGHT=6")
p.write_text("\n".join(out) + "\n", encoding="utf-8")
print("ENV inflight=6")
PY
sed -i 's/TESIS_COMPARE_MAX_INFLIGHT: ${TESIS_COMPARE_MAX_INFLIGHT:-8}/TESIS_COMPARE_MAX_INFLIGHT: ${TESIS_COMPARE_MAX_INFLIGHT:-6}/' prototipo/deploy/docker-compose.kvm8.yml || true
docker compose --env-file prototipo/.env \
  -f prototipo/deploy/docker-compose.yml \
  -f prototipo/deploy/docker-compose.vps.yml \
  -f prototipo/deploy/docker-compose.npm.yml \
  -f prototipo/deploy/docker-compose.kvm8.yml \
  up -d api
sleep 10
docker exec tesis-api printenv TESIS_COMPARE_MAX_INFLIGHT TESIS_HEAVY_S5_MAX
curl -fsS -X POST http://127.0.0.1:8000/v1/compare \
  -H 'Content-Type: application/json' \
  -d '{"message":"warmup DNI RENAPER","history":[],"techniques":["identity","truncate_chars","pruning"]}' \
  -o /tmp/warm.json -w 'warm=%{http_code} time=%{time_total}\n'
python3 -c 'import json;d=json.load(open("/tmp/warm.json"));print("answers",len(d.get("answers") or []))'
curl -fsS http://127.0.0.1:8000/v1/health | python3 -c 'import sys,json;h=json.load(sys.stdin);w=h.get("warmup")or{};print("models",w.get("models"),"skip",w.get("models_skip"))'
echo INFLIGHT6_OK
