"""Módulo de definición de técnicas de compresión.

Lee métodos y secuencias desde archivos externos y las ejecuta
como una cadena de `TechniqueDecorator`. Las técnicas no se llaman entre sí:
el decorador arma chunks, params y query y escribe el resultado en el estado.
"""

from prototipo.compression.catalog import MethodCatalog
from prototipo.compression.decorator import (
    TechniqueDecorator,
    build_decorator_chain,
    prepare_variables,
)
from prototipo.compression.reducer import SequenceContextReducer
from prototipo.compression.runner import run_compression_sequence
from prototipo.compression.sequence import CompressionSequence, SequenceStep
from prototipo.compression.state import CompressionState
from prototipo.compression.technique import EngineTechnique, TechniqueModule

__all__ = [
    "CompressionSequence",
    "CompressionState",
    "MethodCatalog",
    "SequenceContextReducer",
    "SequenceStep",
    "EngineTechnique",
    "TechniqueDecorator",
    "TechniqueModule",
    "build_decorator_chain",
    "prepare_variables",
    "run_compression_sequence",
]
