"""Catálogo externo de métodos de compresión."""

from __future__ import annotations

import importlib
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from prototipo.compression.io import CATALOG_PATH, load_mapping
from prototipo.compression.technique import TechniqueModule
from prototipo.core.exceptions import UnknownMethodError


@dataclass
class MethodSpec:
    method_id: str
    class_path: str
    requires_query: bool = False
    description: str = ""
    default_params: dict[str, Any] = field(default_factory=dict)


class MethodCatalog:
    def __init__(self, specs: dict[str, MethodSpec]):
        self._specs = specs

    @classmethod
    def from_file(cls, path: Path | None = None) -> "MethodCatalog":
        data = load_mapping(path or CATALOG_PATH)
        methods = data.get("methods") or {}
        specs: dict[str, MethodSpec] = {}
        for method_id, raw in methods.items():
            defaults = {}
            raw_params = raw.get("params") or {}
            for key, meta in raw_params.items():
                if isinstance(meta, dict) and "default" in meta:
                    defaults[key] = meta["default"]
                elif not isinstance(meta, dict):
                    defaults[key] = meta
            specs[method_id] = MethodSpec(
                method_id=method_id,
                class_path=raw["class"],
                requires_query=bool(raw.get("requires_query", False)),
                description=str(raw.get("description") or ""),
                default_params=defaults,
            )
        return cls(specs)

    def known(self) -> list[str]:
        return sorted(self._specs)

    def spec(self, method_id: str) -> MethodSpec:
        try:
            return self._specs[method_id]
        except KeyError as exc:
            raise UnknownMethodError(method_id) from exc

    def build(self, method_id: str) -> TechniqueModule:
        spec = self.spec(method_id)
        cls = _import_class(spec.class_path)
        technique = cls()
        technique.method_id = spec.method_id
        technique.requires_query = spec.requires_query
        technique.default_params = dict(spec.default_params)
        return technique


def _import_class(path: str):
    module_name, _, class_name = path.rpartition(".")
    if not module_name:
        raise ValueError(f"class path inválido: {path}")
    module = importlib.import_module(module_name)
    return getattr(module, class_name)
