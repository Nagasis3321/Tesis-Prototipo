#!/bin/bash
# Actualiza secret en tabla auth + Proxy Host con Let's Encrypt HTTPS.
set -euo pipefail

EMAIL="${NPM_EMAIL:-isaacterleski@gmail.com}"
PASS="${NPM_PASS:-changeme}"
LE_EMAIL="${LE_EMAIL:-isaacterleski@gmail.com}"
# HTTPS solo en dominios que ya apuntan al KVM8
DOMAINS="${NPM_DOMAINS:-tesis.ibstudio.tech,ibstudio.tech}"
NPM_URL="${NPM_URL:-http://127.0.0.1:81}"

echo "=== bcrypt ==="
docker run --rm python:3.11-alpine sh -c \
  'pip install -q bcrypt >/dev/null && python -c "import bcrypt; print(bcrypt.hashpw(b\"'"$PASS"'\", bcrypt.gensalt(rounds=13)).decode())"' \
  > /tmp/npm_hash.txt
docker cp /tmp/npm_hash.txt nginx-proxy-manager:/tmp/npm_hash.txt

echo "=== update auth.secret ==="
docker exec -i nginx-proxy-manager python3 - <<'PY'
import sqlite3
hash_ = open("/tmp/npm_hash.txt").read().strip()
con = sqlite3.connect("/data/database.sqlite")
print("auth_before", con.execute("SELECT id,user_id,type,is_deleted FROM auth").fetchall())
con.execute(
    "UPDATE auth SET secret=?, is_deleted=0, modified_on=CURRENT_TIMESTAMP WHERE type='password' AND user_id=1",
    (hash_,),
)
con.commit()
print("auth_after_len", len(con.execute("SELECT secret FROM auth WHERE user_id=1 AND type='password'").fetchone()[0]))
print("user", con.execute("SELECT id,email FROM user WHERE id=1").fetchone())
PY

docker restart nginx-proxy-manager
sleep 6

echo "=== create HTTPS proxy host ==="
python3 - <<PY
import json, urllib.request, urllib.error

NPM = "${NPM_URL}".rstrip("/")
EMAIL = "${EMAIL}"
PASS = "${PASS}"
LE_EMAIL = "${LE_EMAIL}"
DOMAINS = [d.strip() for d in "${DOMAINS}".split(",") if d.strip()]

def req(method, path, data=None, token=None, timeout=180):
    headers = {"Content-Type": "application/json", "Accept": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    body = None if data is None else json.dumps(data).encode()
    r = urllib.request.Request(NPM + path, data=body, headers=headers, method=method)
    try:
        with urllib.request.urlopen(r, timeout=timeout) as res:
            raw = res.read().decode()
            return json.loads(raw) if raw else {}
    except urllib.error.HTTPError as e:
        raise SystemExit(f"{method} {path} -> {e.code} {e.read().decode()[:1000]}")

tok = req("POST", "/api/tokens", {"identity": EMAIL, "secret": PASS})["token"]
print("LOGIN_OK", EMAIL)

existing = req("GET", "/api/nginx/proxy-hosts", token=tok)
if isinstance(existing, list):
    for h in existing:
        print("delete_host", h.get("id"), h.get("domain_names"))
        req("DELETE", f"/api/nginx/proxy-hosts/{h['id']}", token=tok)

payload = {
    "domain_names": DOMAINS,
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
    "certificate_id": "new",
    "ssl_forced": True,
    "meta": {
        "letsencrypt_agree": True,
        "letsencrypt_email": LE_EMAIL,
        "dns_challenge": False,
    },
    "advanced_config": "",
    "hsts_enabled": False,
    "hsts_subdomains": False,
}
created = req("POST", "/api/nginx/proxy-hosts", payload, token=tok, timeout=180)
print("CREATE_OK", json.dumps({
    "id": created.get("id"),
    "domains": created.get("domain_names"),
    "certificate_id": created.get("certificate_id"),
    "ssl_forced": created.get("ssl_forced"),
}, ensure_ascii=False))
print("DONE")
PY

echo "=== smoke ==="
sleep 3
for d in tesis.ibstudio.tech ibstudio.tech; do
  curl -fsS -o /dev/null -w "$d https=%{http_code}\n" --connect-timeout 20 "https://$d/v1/health" || echo "$d https=FAIL"
done
echo "NPM: $EMAIL / $PASS  (password temporal; cambiala en NPM)"
echo "URL: https://tesis.ibstudio.tech"
echo "HTTPS_SETUP_OK"
