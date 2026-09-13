#!/usr/bin/env python3
"""Preflight pre-GitHub / pre-build Docker del prototipo V1.

Correr desde la raíz del workspace:

  py -3 prototipo/deploy/scripts/preflight_github.py

Exit 0 = OK para versionar (avisos posibles). Exit 1 = bloqueadores.
No imprime valores de secretos.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]

BLOCKERS: list[str] = []
WARNINGS: list[str] = []

SECRET_NAME_RE = re.compile(
    r"(^\.env$)|(^\.env\.)|(private\.pem$)|(credentials)|(serviceAccount)|"
    r"(orquestador_v1_last_report\.json$)|(lab_state\.json$)",
    re.I,
)
SECRET_CONTENT_RE = re.compile(
    r"(sk-ant-api03-[A-Za-z0-9_-]{20,})|(gsk_[A-Za-z0-9]{20,})|"
    r"(BEGIN (RSA )?PRIVATE KEY)|"
    r"(TESIS_ADMIN_PASSWORD\s*=\s*(?!cambiar)(?!['\"]?$)([^\s#]{8,}))|"
    r"(TESIS_JWT_SECRET\s*=\s*(?!cambiar)([^\s#]{16,}))",
    re.I,
)

# Archivos que mencionan patrones de secretos a propósito (tests / scanners).
ALLOWLIST_CONTENT = {
    "prototipo/tests/test_secrets.py",
    "prototipo/deploy/scripts/preflight_github.py",
    # Genera secretos en el VPS; el sed pisa el scanner de TESIS_ADMIN_PASSWORD=.
    "prototipo/deploy/scripts/vps_prep_env.sh",
}
REQUIRED_FOR_BUILD = [
    ROOT / "prototipo" / "deploy" / "docker-compose.yml",
    ROOT / "prototipo" / "deploy" / "api.Dockerfile",
    ROOT / "prototipo" / "deploy" / "web.Dockerfile",
    ROOT / "prototipo" / "deploy" / "requirements-s-phases.txt",
    ROOT / "prototipo" / ".env.example",
    ROOT / "prototipo" / "web" / "package.json",
    ROOT / "prototipo" / "web" / "nginx.conf",
    ROOT / "ChatBot_ElMisio-GitLab" / "backend" / "Requirements.txt",
    ROOT / "ChatBot_ElMisio-GitLab" / "backend" / "base_conocimiento_resumido",
    ROOT / "ChatBot_ElMisio-GitLab" / "backend" / "App" / "faiss_index",
    ROOT / ".dockerignore",
    ROOT / ".gitignore",
]


def _rel(path: Path) -> str:
    try:
        return str(path.relative_to(ROOT))
    except ValueError:
        return str(path)


def check_required() -> None:
    for path in REQUIRED_FOR_BUILD:
        if not path.exists():
            BLOCKERS.append(f"Falta para build Docker: {_rel(path)}")
    kb = ROOT / "ChatBot_ElMisio-GitLab" / "backend" / "base_conocimiento_resumido"
    if kb.is_dir():
        pdfs = list(kb.rglob("*.pdf")) + list(kb.rglob("*.PDF"))
        if len(pdfs) < 1:
            BLOCKERS.append("base_conocimiento_resumido sin PDFs")
        elif len(pdfs) < 9:
            WARNINGS.append(f"KB con {len(pdfs)} PDFs (se esperan 9)")
    faiss = ROOT / "ChatBot_ElMisio-GitLab" / "backend" / "App" / "faiss_index"
    if faiss.is_dir() and not any(faiss.rglob("*.faiss")):
        BLOCKERS.append("App/faiss_index sin archivos .faiss")


def check_gitignore_patterns() -> None:
    gi = (ROOT / ".gitignore").read_text(encoding="utf-8", errors="replace")
    for needle in ("**/.env", "**/.env.*", "**/App/keys/", "**/*.pem"):
        if needle not in gi and needle.replace("**/", "") not in gi:
            BLOCKERS.append(f".gitignore no cubre {needle}")
    di = (ROOT / ".dockerignore").read_text(encoding="utf-8", errors="replace")
    if "**/.env" not in di and ".env" not in di:
        BLOCKERS.append(".dockerignore no excluye .env (se filtraría al COPY prototipo/)")


def check_local_secret_files() -> None:
    suspects = [
        ROOT / "prototipo" / ".env",
        ROOT / "ChatBot_ElMisio-GitLab" / "backend" / ".env.dev",
        ROOT / "ChatBot_ElMisio-GitLab" / "backend" / "App" / "keys" / "private.pem",
        ROOT / "prototipo" / "lab" / "data" / "lab_state.json",
    ]
    for path in suspects:
        if path.is_file():
            WARNINGS.append(
                f"Existe localmente {_rel(path)} — debe quedar fuera de git "
                f"(verificar git check-ignore)"
            )


def scan_tracked_like_tree() -> None:
    """Escanea archivos de texto versionables por contenido peligroso."""
    skip_dirs = {
        "node_modules",
        "Dependencies",
        ".venv",
        "__pycache__",
        ".git",
        "Bibliografia",
        ".pytest-tmp",
        ".hf-cache",
        "dist",
        ".angular",
    }
    skip_names = {".env", "private.pem", "lab_state.json", "orquestador_v1_last_report.json"}
    exts = {".py", ".ts", ".md", ".yml", ".yaml", ".json", ".txt", ".example", ".ps1", ".sh"}
    for path in ROOT.rglob("*"):
        if not path.is_file():
            continue
        if any(part in skip_dirs for part in path.parts):
            continue
        # Secretos locales: no deben versionarse; ya se listan como WARN.
        if path.name.startswith(".env") and not path.name.endswith(".example"):
            continue
        if path.name in skip_names or path.suffix.lower() == ".pem":
            continue
        if "App" in path.parts and "keys" in path.parts:
            continue
        if path.suffix.lower() not in exts:
            continue
        if path.stat().st_size > 2_000_000:
            continue
        try:
            text = path.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        if SECRET_CONTENT_RE.search(text):
            if path.name.endswith(".example"):
                continue
            rel = _rel(path).replace("\\", "/")
            if rel in ALLOWLIST_CONTENT:
                continue
            BLOCKERS.append(f"Posible secreto en contenido versionable: {rel}")


def check_compose() -> None:
    compose = (ROOT / "prototipo" / "deploy" / "docker-compose.yml").read_text(
        encoding="utf-8", errors="replace"
    )
    if "TESIS_LAB_SEED: demo" in compose:
        BLOCKERS.append("compose todavía fuerza TESIS_LAB_SEED=demo")
    if "ANTHROPIC_API_KEY: ${ANTHROPIC_API_KEY" in compose:
        WARNINGS.append(
            "compose redefine ANTHROPIC_API_KEY desde host (puede pisar .env vacío)"
        )
    if "../../prototipo:/app/prototipo" in compose:
        WARNINGS.append("bind mount de prototipo activo (comentar en VPS)")


def main() -> int:
    print("=== Preflight GitHub / Docker V1 ===")
    print(f"root: {ROOT}")
    check_required()
    check_gitignore_patterns()
    check_local_secret_files()
    scan_tracked_like_tree()
    check_compose()

    for w in WARNINGS:
        print(f"WARN  {w}")
    for b in BLOCKERS:
        print(f"FAIL  {b}")

    if BLOCKERS:
        print(f"\nVEREDICTO: BLOQUEADO ({len(BLOCKERS)} fallos, {len(WARNINGS)} avisos)")
        print("No subas a GitHub hasta resolver los FAIL.")
        print("Si .env local tiene clave real, rotála en el proveedor si pudo filtrarse.")
        return 1
    print(f"\nVEREDICTO: OK ({len(WARNINGS)} avisos)")
    print("Siguiente: git status y confirmar que .env/.pem no aparecen")
    print("Build: docker compose -f prototipo/deploy/docker-compose.yml build")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
