"""Módulos S5: una carpeta por técnica, un contrato compartido.

Cada subpaquete expone un `CompressionEngine.apply(TechniqueInput) -> TechniqueOutput`.
Las clases públicas del catálogo viven en `prototipo.compression.techniques`
y solo adaptan ese motor al `TechniqueModule` que ya conoce el decorator.
"""

from prototipo.compression.contract import (
    BACKEND_LIBRARY,
    BACKEND_OFFLINE,
    FAMILY_COMPACT,
    FAMILY_CONTROL,
    FAMILY_PROMPT,
    FAMILY_PRUNE,
    FAMILY_RERANK,
    FAMILY_SUMMARIZE,
    FAMILY_TRUNCATE,
    META_BACKEND,
    META_EXTRACTIVE,
    META_FAMILY,
    META_METHOD,
    META_UNIT,
    UNIT_CHUNK,
    UNIT_SENTENCE,
    UNIT_TOKEN,
    CompressionEngine,
    TechniqueInput,
    TechniqueOutput,
)

__all__ = [
    "BACKEND_LIBRARY",
    "BACKEND_OFFLINE",
    "FAMILY_COMPACT",
    "FAMILY_CONTROL",
    "FAMILY_PROMPT",
    "FAMILY_PRUNE",
    "FAMILY_RERANK",
    "FAMILY_SUMMARIZE",
    "FAMILY_TRUNCATE",
    "META_BACKEND",
    "META_EXTRACTIVE",
    "META_FAMILY",
    "META_METHOD",
    "META_UNIT",
    "UNIT_CHUNK",
    "UNIT_SENTENCE",
    "UNIT_TOKEN",
    "CompressionEngine",
    "TechniqueInput",
    "TechniqueOutput",
]
