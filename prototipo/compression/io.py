"""Carga YAML/JSON de catálogo y secuencias."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any


PACKAGE_DIR = Path(__file__).resolve().parent
CATALOG_PATH = PACKAGE_DIR / "catalog" / "methods.yaml"
SEQUENCES_DIR = PACKAGE_DIR / "sequences"


def load_mapping(path: Path) -> dict[str, Any]:
    text = path.read_text(encoding="utf-8")
    suffix = path.suffix.lower()
    if suffix == ".json":
        data = json.loads(text)
    else:
        try:
            import yaml  # type: ignore
        except ImportError as exc:
            raise RuntimeError(
                "Para archivos .yaml hace falta PyYAML (`pip install pyyaml`) "
                "o usá un .json equivalente."
            ) from exc
        data = yaml.safe_load(text)
    if not isinstance(data, dict):
        raise ValueError(f"El archivo {path} debe contener un objeto/mapping.")
    return data
