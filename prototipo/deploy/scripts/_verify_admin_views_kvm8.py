#!/usr/bin/env python3
"""Smoke KVM8: login + /stats + meta panel + Redis pointer."""

from __future__ import annotations

import json
import subprocess
import time
import urllib.request
from pathlib import Path


def env_get(path: Path, key: str) -> str:
    for line in path.read_text(encoding="utf-8", errors="ignore").splitlines():
        if line.startswith(f"{key}="):
            return line.split("=", 1)[1].strip().strip('"').strip("'")
    return ""


def main() -> None:
    env_path = Path("/home/isaac/Tesis-Prototipo/prototipo/.env")
    user = env_get(env_path, "TESIS_ADMIN_USER")
    password = env_get(env_path, "TESIS_ADMIN_PASSWORD")
    if not user or not password:
        users = env_get(env_path, "TESIS_ADMIN_USERS")
        pair = (users.split(",")[0] if users else "").strip()
        user, _, password = pair.partition(":")
    if not user or not password:
        raise SystemExit("admin credentials missing in .env")

    login_req = urllib.request.Request(
        "http://127.0.0.1:8000/v1/auth/login",
        data=json.dumps({"username": user, "password": password}).encode(),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    tok = json.load(urllib.request.urlopen(login_req, timeout=30))["access_token"]
    headers = {"Authorization": f"Bearer {tok}"}

    def get(url: str):
        t0 = time.time()
        req = urllib.request.Request(url, headers=headers)
        body = json.loads(urllib.request.urlopen(req, timeout=90).read())
        return body, (time.time() - t0) * 1000

    stats, ms = get("http://127.0.0.1:8000/v1/lab/stats")
    print(
        f"stats_ms={ms:.0f} view={stats.get('view')} "
        f"has_state={'state' in stats} methods={len(stats.get('methods') or [])}"
    )
    meta, ms2 = get("http://127.0.0.1:8000/v1/lab/admin/views/panel/meta")
    print(
        f"panel_meta_ms={ms2:.0f} bytes={meta.get('bytes')} "
        f"path={meta.get('path')} sha12={str(meta.get('sha256') or '')[:12]}"
    )
    _, ms3 = get("http://127.0.0.1:8000/v1/lab/stats")
    print(f"stats2_ms={ms3:.0f}")

    keys = subprocess.check_output(
        ["docker", "exec", "tesis-redis", "redis-cli", "KEYS", "tesis:admin:view:*"],
        text=True,
    ).strip()
    print("redis_keys=", keys.replace("\n", ", ")[:400] or "(none)")
    if keys:
        k = keys.splitlines()[0]
        v = subprocess.check_output(
            ["docker", "exec", "tesis-redis", "redis-cli", "GET", k],
            text=True,
        ).strip()
        print(f"pointer_len={len(v)}")

    path = str(meta.get("path") or "")
    if path:
        out = subprocess.check_output(["docker", "exec", "tesis-api", "ls", "-la", path], text=True)
        print("file:", out.strip())

    mounts = json.loads(
        subprocess.check_output(
            ["docker", "inspect", "tesis-api", "--format", "{{json .Mounts}}"],
            text=True,
        )
    )
    admin_mounts = [
        (m.get("Name") or m.get("Source"), m.get("Destination"))
        for m in mounts
        if "admin-views" in str(m.get("Destination") or "") or "admin-views" in str(m.get("Name") or "")
    ]
    print("admin_mounts=", admin_mounts)

    pub = urllib.request.urlopen("https://tesis.ibstudio.tech/api/v1/health", timeout=30).read()
    print("public_ok", b'"ok":true' in pub.replace(b" ", b""))


if __name__ == "__main__":
    main()
