#!/bin/bash
# Crea Proxy Host tesis.ibstudio.tech → tesis-web + /api → tesis-api (vía API NPM).
set -euo pipefail

NPM="${NPM_URL:-http://127.0.0.1:81}"
EMAIL="${NPM_EMAIL:-admin@example.com}"
PASS="${NPM_PASS:-changeme}"

echo "=== login NPM ==="
TOKEN=$(curl -fsS -X POST "$NPM/api/tokens" \
  -H 'Content-Type: application/json' \
  -d "{\"identity\":\"$EMAIL\",\"secret\":\"$PASS\"}" | python3 -c 'import sys,json; print(json.load(sys.stdin)["token"])')

AUTH="Authorization: Bearer $TOKEN"

echo "=== proxy hosts actuales ==="
curl -fsS -H "$AUTH" "$NPM/api/nginx/proxy-hosts" | python3 -m json.tool | head -40

# Payload: front + custom location /api/
BODY=$(python3 - <<'PY'
import json
print(json.dumps({
  "domain_names": ["tesis.ibstudio.tech", "ibstudio.tech"],
  "forward_scheme": "http",
  "forward_host": "tesis-web",
  "forward_port": 80,
  "caching_enabled": False,
  "block_exploits": False,
  "allow_websocket_upgrade": True,
  "http2_support": True,
  "enabled": True,
  "locations": [
    {
      "path": "/api/",
      "forward_scheme": "http",
      "forward_host": "tesis-api",
      "forward_port": 8000,
      "forward_path": "/",
      "advanced_config": "proxy_buffering off;\nproxy_read_timeout 600s;\nproxy_send_timeout 600s;",
    },
    {
      "path": "/v1/",
      "forward_scheme": "http",
      "forward_host": "tesis-api",
      "forward_port": 8000,
      "forward_path": "/v1/",
      "advanced_config": "proxy_buffering off;\nproxy_read_timeout 600s;",
    },
  ],
  "access_list_id": "0",
  "certificate_id": 0,
  "ssl_forced": False,
  "meta": {"letsencrypt_agree": False, "dns_challenge": False},
  "advanced_config": "",
  "hsts_enabled": False,
  "hsts_subdomains": False,
}))
PY
)

echo "=== crear proxy host ==="
RESP=$(curl -fsS -X POST "$NPM/api/nginx/proxy-hosts" \
  -H "$AUTH" -H 'Content-Type: application/json' \
  -d "$BODY")
echo "$RESP" | python3 -m json.tool | head -50

echo "=== prueba ==="
sleep 2
curl -fsS -o /dev/null -w "tesis_host=%{http_code}\n" -H 'Host: tesis.ibstudio.tech' http://127.0.0.1/ || true
curl -fsS -o /dev/null -w "health=%{http_code}\n" -H 'Host: tesis.ibstudio.tech' http://127.0.0.1/v1/health || true
echo DONE
