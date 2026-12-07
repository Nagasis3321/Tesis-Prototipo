#!/bin/bash
# Despliega ordenación de recursos KVM8 (familias S5 + CPU/LLM split).
set -euo pipefail
REPO=/home/isaac/Tesis-Prototipo
PATCH=/tmp/kvm8_patch
cd "$REPO"

echo "=== copiar fuentes ==="
install -m 644 -o isaac -g isaac "$PATCH/docker-compose.kvm8.yml" prototipo/deploy/docker-compose.kvm8.yml
install -m 644 -o isaac -g isaac "$PATCH/docker-compose.npm.yml" prototipo/deploy/docker-compose.npm.yml
install -m 644 -o isaac -g isaac "$PATCH/orchestrator.py" prototipo/orchestration/orchestrator.py
install -m 644 -o isaac -g isaac "$PATCH/compare.py" prototipo/http/compare.py
install -m 644 -o isaac -g isaac "$PATCH/compare_limits.py" prototipo/http/compare_limits.py
install -m 644 -o isaac -g isaac "$PATCH/runtime_threads.py" prototipo/runtime_threads.py
install -m 644 -o isaac -g isaac "$PATCH/runtime_infer_slots.py" prototipo/runtime_infer_slots.py
install -m 644 -o isaac -g isaac "$PATCH/llm.py" prototipo/adapters/anthropic/llm.py
install -m 644 -o isaac -g isaac "$PATCH/limits.py" prototipo/adapters/anthropic/limits.py
install -m 644 -o isaac -g isaac "$PATCH/semantic.py" prototipo/compression/modules/pruning/semantic.py
install -m 644 -o isaac -g isaac "$PATCH/summarization_engine.py" prototipo/compression/modules/summarization/engine.py
install -m 644 -o isaac -g isaac "$PATCH/rerank_library.py" prototipo/compression/modules/rerank/library.py
install -m 644 -o isaac -g isaac "$PATCH/llmlingua_reducer.py" prototipo/adapters/llmlingua/reducer.py
if [[ -f "$PATCH/api.Dockerfile" ]]; then
  install -m 644 -o isaac -g isaac "$PATCH/api.Dockerfile" prototipo/deploy/api.Dockerfile
fi
if [[ -f "$PATCH/requirements-s-phases.txt" ]]; then
  install -m 644 -o isaac -g isaac "$PATCH/requirements-s-phases.txt" prototipo/deploy/requirements-s-phases.txt
fi
if [[ -f "$PATCH/OPTIMIZACION_KVM8.md" ]]; then
  install -m 644 -o isaac -g isaac "$PATCH/OPTIMIZACION_KVM8.md" prototipo/deploy/OPTIMIZACION_KVM8.md
fi
if [[ -f "$PATCH/kvm8_deploy_parallel.sh" ]]; then
  install -m 755 -o isaac -g isaac "$PATCH/kvm8_deploy_parallel.sh" prototipo/deploy/scripts/kvm8_deploy_parallel.sh
fi

echo "=== knobs .env (golpe grande) ==="
python3 - <<'PY'
from pathlib import Path
p = Path("/home/isaac/Tesis-Prototipo/prototipo/.env")
text = p.read_text(encoding="utf-8")
updates = {
    "TESIS_COMPARE_S4_INFLIGHT": "16",
    "TESIS_COMPARE_CPU_INFLIGHT": "10",
    "TESIS_COMPARE_MAX_INFLIGHT": "10",
    "TESIS_COMPARE_ADMIT_QUEUE": "2",
    "TESIS_COMPARE_RETRY_AFTER_S": "120",
    "TESIS_COMPARE_LLM_INFLIGHT": "16",
    "TESIS_ANTHROPIC_MAX_INFLIGHT": "10",
    "TESIS_ANTHROPIC_MAX_RETRIES": "5",
    "TESIS_S4_FAST_SOFT_ROUTE": "1",
    "TESIS_S4_VEC_ALL_QUERIES": "0",
    "TESIS_S4_TOPK_LEX": "40",
    "TESIS_S4_TOPK_VEC": "40",
    "TESIS_S4_HISTORY_PARALLEL": "1",
    "TESIS_S5_GLOBAL_MAX": "4",
    "TESIS_HEAVY_S5_MAX": "4",
    "TESIS_S5_SLOTS_LLMLINGUA": "2",
    "TESIS_S5_SLOTS_PRUNING": "2",
    "TESIS_S5_SLOTS_SUMMARIZATION": "1",
    "TESIS_S5_SLOTS_RERANK": "2",
    "TESIS_TORCH_NUM_THREADS": "2",
    "TESIS_TORCH_HEAVY_THREADS": "2",
    "TESIS_ANSWER_CACHE": "0",
    "TESIS_S4_CACHE": "1",
    "TESIS_S5_CACHE": "1",
    "PROTOTIPO_RAGAS_SYNC": "0",
    "TESIS_HARDWARE_LABEL": "Hostinger KVM 8",
}
lines = text.splitlines()
seen=set()
out=[]
for line in lines:
    if not line or line.strip().startswith("#") or "=" not in line:
        out.append(line); continue
    k,_,_ = line.partition("=")
    k=k.strip()
    if k in updates:
        out.append(f"{k}={updates[k]}"); seen.add(k)
    else:
        out.append(line)
for k,v in updates.items():
    if k not in seen:
        out.append(f"{k}={v}")
p.write_text("\n".join(out)+"\n", encoding="utf-8")
print("ENV_OK", sorted(updates))
PY
chown isaac:isaac prototipo/.env
chmod 600 prototipo/.env

cat > prototipo/deploy/.vps_profile <<'EOF'
export TESIS_COMPOSE_KVM8=1
export TESIS_COMPOSE_HOST_NGINX=0
EOF
chown isaac:isaac prototipo/deploy/.vps_profile

if [[ -d .hf-cache ]] && [[ ! -d .hf-cache/hub/models--cross-encoder--mmarco-mMiniLMv2-L12-H384-v1 ]]; then
  echo "=== apartar .hf-cache incompleto ==="
  mv .hf-cache ".hf-cache.broken.$(date +%Y%m%d%H%M%S)" || true
fi

echo "=== compose up --build ==="
source prototipo/deploy/.vps_profile
bash prototipo/deploy/scripts/vps_prep_env.sh
COMPOSE=(
  docker compose
  --env-file prototipo/.env
  -f prototipo/deploy/docker-compose.yml
  -f prototipo/deploy/docker-compose.vps.yml
  -f prototipo/deploy/docker-compose.npm.yml
  -f prototipo/deploy/docker-compose.kvm8.yml
)
"${COMPOSE[@]}" up -d --build --remove-orphans
"${COMPOSE[@]}" ps

echo "=== wait health ==="
HJSON=/home/isaac/h_kvm8.json
for i in $(seq 1 40); do
  if curl -fsS -o "$HJSON" http://127.0.0.1:8000/v1/health 2>/dev/null; then
    python3 - <<PY
import json
h=json.load(open("$HJSON"))
w=h.get("warmup") or {}
print("db_ok", h.get("db_ok"), "models", w.get("models"), "ok", w.get("models_ok"), "skip", w.get("models_skip"))
PY
    docker exec tesis-api printenv \
      TESIS_COMPARE_S4_INFLIGHT TESIS_COMPARE_CPU_INFLIGHT \
      TESIS_COMPARE_LLM_INFLIGHT TESIS_ANTHROPIC_MAX_INFLIGHT \
      TESIS_S5_GLOBAL_MAX TESIS_S5_SLOTS_LLMLINGUA \
      TESIS_S5_SLOTS_PRUNING TESIS_S5_SLOTS_SUMMARIZATION \
      TESIS_TORCH_HEAVY_THREADS
    break
  fi
  echo "retry $i"; sleep 6
done

docker exec tesis-api python -c "import sqlalchemy; print(sqlalchemy.__version__)" || true
VER=$(docker exec tesis-api python -c "import sqlalchemy; print(sqlalchemy.__version__)" 2>/dev/null || echo "")
if [[ "$VER" == 2.1* ]]; then
  echo "=== hotfix sqlalchemy 2.0.43 ==="
  docker exec tesis-api pip install --no-cache-dir --force-reinstall "sqlalchemy==2.0.43" "psycopg2-binary==2.9.10"
  docker restart tesis-api
  sleep 15
fi

curl -fsS http://127.0.0.1:8000/v1/health | python3 -c 'import sys,json;h=json.load(sys.stdin);w=h.get("warmup")or{};print("FINAL db",h.get("db_ok"),"models",w.get("models"),"skip",w.get("models_skip"))'
echo DEPLOY_PARALLEL_OK
