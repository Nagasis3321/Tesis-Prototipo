"""Localiza el backend ElMisio y lo pone en sys.path sin importar App al cargar el núcleo."""

from __future__ import annotations

import os
import sys
from pathlib import Path

TESIS_ROOT = Path(__file__).resolve().parents[3]
_default_backend = TESIS_ROOT / "ChatBot_ElMisio-GitLab" / "backend"
BACKEND_ROOT = Path(os.environ.get("ELMISIO_BACKEND_ROOT", str(_default_backend)))
TEMPLATE_PATH = BACKEND_ROOT / "App" / "templates" / "chatbot_behaviour_template.txt"


def ensure_backend_on_path() -> Path:
    root = BACKEND_ROOT
    if not root.is_dir():
        raise FileNotFoundError(f"Backend ElMisio no encontrado en {root}")
    s = str(root)
    if s not in sys.path:
        sys.path.insert(0, s)
    return root


def load_system_template() -> str:
    if TEMPLATE_PATH.is_file():
        return TEMPLATE_PATH.read_text(encoding="utf-8")
    return (
        "Sos un Chatbot llamado ElMisio, un asistente de consultas "
        "sobre organismos de Misiones."
    )
