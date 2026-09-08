"""Secuencia nombrada de llamadas a técnicas (archivo externo)."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from prototipo.compression.io import SEQUENCES_DIR, load_mapping
from prototipo.core.exceptions import SequenceNameMismatchError, UnknownSequenceError


@dataclass
class SequenceStep:
    method: str
    params: dict[str, Any] = field(default_factory=dict)


@dataclass
class CompressionSequence:
    name: str
    steps: list[SequenceStep]
    description: str = ""

    @classmethod
    def from_mapping(cls, data: dict[str, Any], fallback_name: str = "") -> "CompressionSequence":
        name = str(data.get("name") or fallback_name)
        if not name:
            raise ValueError("La secuencia necesita un 'name' asociado a su contenido.")
        raw_steps = data.get("steps") or []
        if not raw_steps:
            raise ValueError(f"La secuencia '{name}' no tiene steps.")
        steps = [
            SequenceStep(method=str(item["method"]), params=dict(item.get("params") or {}))
            for item in raw_steps
        ]
        return cls(
            name=name,
            steps=steps,
            description=str(data.get("description") or ""),
        )


def list_named_sequences(sequences_dir: Path | None = None) -> list[str]:
    """Nombres de archivos YAML/JSON en `sequences/` (stem = name)."""
    directory = sequences_dir or SEQUENCES_DIR
    names: list[str] = []
    if not directory.is_dir():
        return names
    for path in sorted(directory.iterdir()):
        if path.suffix.lower() in {".yaml", ".yml", ".json"}:
            names.append(path.stem)
    return names


def load_sequence(name_or_path: str | Path, sequences_dir: Path | None = None) -> CompressionSequence:
    """Carga por nombre (`rerank_then_truncate`) o por path al YAML/JSON."""
    directory = sequences_dir or SEQUENCES_DIR
    path = Path(name_or_path)
    if path.suffix.lower() in {".yaml", ".yml", ".json"} and path.is_file():
        target = path
    else:
        name = path.stem if path.suffix else str(name_or_path)
        target = None
        for suffix in (".yaml", ".yml", ".json"):
            candidate = directory / f"{name}{suffix}"
            if candidate.is_file():
                target = candidate
                break
        if target is None:
            raise UnknownSequenceError(str(name_or_path))
    data = load_mapping(target)
    spec = CompressionSequence.from_mapping(data, fallback_name=target.stem)
    if spec.name != target.stem:
        raise SequenceNameMismatchError(target.stem, spec.name)
    return spec
