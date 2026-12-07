#!/bin/bash
set -euo pipefail
echo "=== health local ==="
curl -fsS http://127.0.0.1:8000/v1/health | python3 -c 'import sys,json;h=json.load(sys.stdin);w=h.get("warmup")or{};print("db",h.get("db_ok"),"models",w.get("models"),"skip",w.get("models_skip"),"q",w.get("questions"),"ok",h.get("ok"))'

echo "=== via NPM Host header ==="
curl -fsS -o /dev/null -w "v1_health=%{http_code}\n" -H 'Host: tesis.ibstudio.tech' http://127.0.0.1/v1/health
curl -fsS -o /dev/null -w "api_v1_health=%{http_code}\n" -H 'Host: tesis.ibstudio.tech' http://127.0.0.1/api/v1/health || echo api_v1_health=FAIL
curl -sS -o /tmp/api_body.txt -w "api_v1_health_body=%{http_code}\n" -H 'Host: tesis.ibstudio.tech' http://127.0.0.1/api/v1/health || true
head -c 300 /tmp/api_body.txt; echo

echo "=== https public ==="
curl -fsS -o /dev/null -w "https_v1=%{http_code}\n" https://tesis.ibstudio.tech/v1/health || true
curl -sS -o /tmp/https_api.txt -w "https_api=%{http_code}\n" https://tesis.ibstudio.tech/api/v1/health || true
head -c 400 /tmp/https_api.txt; echo

echo "=== npm conf ==="
docker exec nginx-proxy-manager sh -c 'ls /data/nginx/proxy_host/; cat /data/nginx/proxy_host/*.conf 2>/dev/null | head -120'

echo "=== api recent errors ==="
docker logs tesis-api --tail 80 2>&1 | grep -iE 'error|exception|compare|404|500|warmup|CORS' | tail -30 || true

echo "=== web container ==="
docker exec tesis-web sh -c 'ls /usr/share/nginx/html | head; grep -R "api/v1" /usr/share/nginx/html/*.js 2>/dev/null | head -3 || true'
