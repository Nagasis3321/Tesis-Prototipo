#!/bin/bash
set -euo pipefail
echo "=== docker ps ==="
docker ps --format 'table {{.Names}}\t{{.Status}}\t{{.Ports}}'
echo "=== api logs (db/error) ==="
docker logs tesis-api --tail 100 2>&1 | grep -iE 'error|postgres|database|db_ok|warmup|JSONDecode|OSError|started' | tail -40 || true
echo "=== health ==="
curl -fsS http://127.0.0.1:8000/v1/health | python3 -m json.tool | head -80
echo "=== hf ==="
du -sh /home/isaac/Tesis-Prototipo/.hf-cache
grep -E 'HF_MIGRATE|error' /home/isaac/hf_migrate.log || true
pgrep -af kvm8_migrate_hf || echo HF_IDLE
echo "=== nginx ==="
curl -fsS -o /dev/null -w "health=%{http_code}\n" http://127.0.0.1/v1/health
curl -fsS -o /dev/null -w "root=%{http_code}\n" http://127.0.0.1/
