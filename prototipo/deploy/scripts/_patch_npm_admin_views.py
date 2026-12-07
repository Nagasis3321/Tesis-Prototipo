#!/usr/bin/env python3
"""Inserta volumen admin-views en docker-compose.npm.yml (override)."""

from pathlib import Path

p = Path(__file__).resolve().parents[1] / "docker-compose.npm.yml"
text = p.read_text(encoding="utf-8")
needle = (
    "      - ../../ChatBot_ElMisio-GitLab/backend/data:"
    "/app/ChatBot_ElMisio-GitLab/backend/data:ro\n"
)
insert = (
    needle
    + "      # Vistas admin materializadas (Redis solo guarda punteros path/sha).\n"
    + "      - admin-views:/var/lib/tesis/admin-views\n"
)
if "admin-views:/var/lib/tesis/admin-views" in text:
    print("already_present")
elif needle not in text:
    raise SystemExit("needle missing in docker-compose.npm.yml")
else:
    p.write_text(text.replace(needle, insert, 1), encoding="utf-8")
    print("patched")
