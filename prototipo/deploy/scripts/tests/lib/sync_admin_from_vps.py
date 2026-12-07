"""Copia TESIS_ADMIN_* del VPS a vps_admin.env (gitignored) vía SSH.

Uso (PowerShell):
  py -3 prototipo/deploy/scripts/tests/lib/sync_admin_from_vps.py

Requiere clave SSH (default KVM8: id_ed25519_kvm8). No imprime secretos.
"""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
import tempfile
from pathlib import Path

_HERE = Path(__file__).resolve().parent
OUT = _HERE / "vps_admin.env"
DEFAULT_HOST = os.environ.get("TESIS_VPS_SSH", "isaac@189.24.33.28")
DEFAULT_KEY = Path(
    os.environ.get(
        "TESIS_VPS_SSH_KEY",
        str(Path.home() / ".ssh" / "id_ed25519_kvm8"),
    )
)

REMOTE_SCRIPT = """#!/usr/bin/env python3
from pathlib import Path
p = Path.home() / "Tesis-Prototipo" / "prototipo" / ".env"
keys = {}
for line in p.read_text(encoding="utf-8", errors="replace").splitlines():
    line = line.strip()
    if not line or line.startswith("#") or "=" not in line:
        continue
    k, v = line.split("=", 1)
    keys[k.strip()] = v.strip().strip('"').strip("'")
for k in (
    "TESIS_ADMIN_USER",
    "TESIS_ADMIN_PASSWORD",
    "TESIS_ADMIN_USERS",
    "TESIS_ADMIN_PASSWORD_HASH",
):
    print(f"{k}={keys.get(k, '')}")
"""


def _run(cmd: list[str]) -> str:
    return subprocess.check_output(cmd, stderr=subprocess.STDOUT, text=True)


def main() -> int:
    p = argparse.ArgumentParser(description="Sync admin credentials from VPS")
    p.add_argument("--host", default=os.environ.get("TESIS_VPS_SSH", DEFAULT_HOST))
    p.add_argument("--identity", default=str(DEFAULT_KEY))
    p.add_argument("--out", default=str(OUT))
    args = p.parse_args()

    identity = Path(args.identity)
    if not identity.is_file():
        print(f"FAIL: no existe clave SSH {identity}", file=sys.stderr)
        return 2

    ssh_base = [
        "ssh",
        "-i",
        str(identity),
        "-o",
        "IdentitiesOnly=yes",
        "-o",
        "BatchMode=yes",
        "-o",
        "ConnectTimeout=20",
        args.host,
    ]
    scp_base = [
        "scp",
        "-i",
        str(identity),
        "-o",
        "IdentitiesOnly=yes",
        "-o",
        "BatchMode=yes",
        "-o",
        "ConnectTimeout=20",
    ]

    with tempfile.TemporaryDirectory() as tmp:
        local_py = Path(tmp) / "dump_admin.py"
        local_py.write_text(REMOTE_SCRIPT, encoding="utf-8", newline="\n")
        remote_py = "/tmp/tesis_dump_admin.py"
        try:
            _run([*scp_base, str(local_py), f"{args.host}:{remote_py}"])
            out = _run([*ssh_base, f"python3 {remote_py}; rm -f {remote_py}"])
        except subprocess.CalledProcessError as exc:
            print(f"FAIL: ssh/scp exit {exc.returncode}", file=sys.stderr)
            print((exc.output or "")[:400], file=sys.stderr)
            return 2

    lines = [ln for ln in out.splitlines() if ln.startswith("TESIS_ADMIN_")]
    if not any(ln.startswith("TESIS_ADMIN_PASSWORD=") and ln.split("=", 1)[1] for ln in lines):
        print("FAIL: el VPS no devolvió TESIS_ADMIN_PASSWORD", file=sys.stderr)
        return 1

    payload = (
        "# Generado por sync_admin_from_vps.py — NO COMMIT\n"
        "# Pisa el admin del prototipo/.env local al correr el kit pre-público.\n"
        + "\n".join(lines)
        + "\n"
    )
    Path(args.out).write_text(payload, encoding="utf-8")
    pw_line = next(ln for ln in lines if ln.startswith("TESIS_ADMIN_PASSWORD="))
    user_line = next(
        (ln for ln in lines if ln.startswith("TESIS_ADMIN_USER=")),
        "TESIS_ADMIN_USER=admin",
    )
    print(f"OK: escribió {args.out}")
    print(f"  {user_line}")
    print(f"  TESIS_ADMIN_PASSWORD len={len(pw_line.split('=', 1)[1])}")
    users = next((ln for ln in lines if ln.startswith("TESIS_ADMIN_USERS=")), "")
    if users and users.split("=", 1)[1]:
        names = [
            c.split(":", 1)[0]
            for c in users.split("=", 1)[1].split(",")
            if ":" in c
        ]
        print(f"  TESIS_ADMIN_USERS names={names}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
