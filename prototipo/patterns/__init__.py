"""Patrones de composición (Decorator + Observer)."""

from prototipo.patterns.decorators import (
    CompressingRetriever,
    MetricsLlmClient,
    MetricsRetriever,
    RerankingRetriever,
)
from prototipo.patterns.observers import DebugPrintObserver, MetricsObserver, RecordingObserver

__all__ = [
    "CompressingRetriever",
    "DebugPrintObserver",
    "MetricsLlmClient",
    "MetricsObserver",
    "MetricsRetriever",
    "RecordingObserver",
    "RerankingRetriever",
]
