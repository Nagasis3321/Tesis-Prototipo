#!/usr/bin/env python3
"""Crea Proxy Host en NPM vía API (login + POST)."""
import json
import os
import sys
import urllib.error
import urllib.request

NPM = os.environ.get("NPM_URL", "http://127.0.0.1:81").rstrip("/")
EMAIL = os.environ.get("NPM_EMAIL", "admin@example.com")
PASS = os.environ.get("NPM_PASS", "changeme")
DOMAINS = [
    d.strip()
    for d in os.environ.get(
        "NPM_DOMAINS",
        "tesis.ibstudiosoluciones.cloud,ibstudiosoluciones.cloud,tesis.ibstudio.tech,ibstudio.tech",
    ).split(",")
    if d.strip()
]


def req(method, path, data=None, token=None):
    headers = {"Content-Type": "application/json", "Accept": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    body = None if data is None else json.dumps(data).encode()
    r = urllib.request.Request(NPM + path, data=body, headers=headers, method=method)
    with urllib.request.urlopen(r, timeout=30) as res:
        raw = res.read().decode()
        return json.loads(raw) if raw else {}


def main():
    try:
        tok = req("POST", "/api/tokens", {"identity": EMAIL, "secret": PASS})["token"]
    except urllib.error.HTTPError as e:
        print("LOGIN_FAIL", e.code, e.read().decode()[:300], file=sys.stderr)
        sys.exit(2)
    print("LOGIN_OK")

    existing = req("GET", "/api/nginx/proxy-hosts", token=tok)
    print("existing_hosts", len(existing) if isinstance(existing, list) else existing)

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
        "certificate_id": 0,
        "ssl_forced": False,
        "meta": {"letsencrypt_agree": False, "dns_challenge": False},
        "advanced_config": "",
        "hsts_enabled": False,
        "hsts_subdomains": False,
    }

    try:
        created = req("POST", "/api/nginx/proxy-hosts", payload, token=tok)
    except urllib.error.HTTPError as e:
        print("CREATE_FAIL", e.code, e.read().decode()[:500], file=sys.stderr)
        sys.exit(3)

    print("CREATE_OK", json.dumps({"id": created.get("id"), "domains": created.get("domain_names")}, ensure_ascii=False))
    print("DONE")


if __name__ == "__main__":
    main()
