#!/bin/bash
set -euo pipefail
for i in $(seq 1 20); do
  if curl -fsS http://127.0.0.1:8000/v1/health >/tmp/h.json 2>/dev/null; then
    python3 - <<'PY'
import json
h=json.load(open("/tmp/h.json"))
w=h.get("warmup") or {}
print("db", h.get("db_ok"), "models", w.get("models"), "ok", w.get("models_ok"), "skip", w.get("models_skip"))
PY
    break
  fi
  echo "wait $i"
  sleep 6
done
docker exec tesis-api printenv TESIS_COMPARE_MAX_INFLIGHT TESIS_HEAVY_S5_MAX
curl -fsS -X POST http://127.0.0.1:8000/v1/compare \
  -H 'Content-Type: application/json' \
  -d '{"message":"warmup2 DNI RENAPER","history":[],"techniques":["identity","truncate_chars","pruning"]}' \
  -o /tmp/warm.json -w 'warm=%{http_code} t=%{time_total}\n'
python3 -c 'import json;d=json.load(open("/tmp/warm.json"));print("answers",len(d.get("answers") or []))'
echo WARM_OK
