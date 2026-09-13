"""Análisis no humano (Fase 3): métricas RAGAS sobre respuestas.

Persistencia canónica: tabla `lab_ragas_scores`.
Los símbolos pesados (service) se cargan lazy para evitar ciclos de import.
"""

from __future__ import annotations

from typing import Any

from prototipo.evaluation.non_human.aggregate import (
    aggregate_from_lab_state,
    aggregate_from_store,
    aggregate_records,
    technique_table_for_ui,
)
from prototipo.evaluation.non_human.contract import (
    METRIC_KEYS,
    SCHEMA_VERSION,
    pending_ragas,
    ready_ragas,
    skipped_ragas,
)
from prototipo.evaluation.non_human.engine import (
    LibraryRagasEngine,
    SkipRagasEngine,
    StubRagasEngine,
    resolve_engine,
)
from prototipo.evaluation.non_human.persist import NonHumanRunStore, new_run_id

__all__ = [
    "METRIC_KEYS",
    "SCHEMA_VERSION",
    "ContentJudgeEngine",
    "LibraryRagasEngine",
    "NonHumanAnalysisService",
    "NonHumanRunStore",
    "SkipRagasEngine",
    "StubRagasEngine",
    "aggregate_from_lab_state",
    "aggregate_from_store",
    "aggregate_records",
    "analyze_user_facing",
    "attach_ragas_branch",
    "new_run_id",
    "pending_ragas",
    "ready_ragas",
    "resolve_engine",
    "skipped_ragas",
    "technique_table_for_ui",
]


def __getattr__(name: str) -> Any:
    if name == "NonHumanAnalysisService":
        from prototipo.evaluation.non_human.service import NonHumanAnalysisService

        return NonHumanAnalysisService
    if name == "analyze_user_facing":
        from prototipo.evaluation.non_human.service import analyze_user_facing

        return analyze_user_facing
    if name == "attach_ragas_branch":
        from prototipo.evaluation.non_human.service import attach_ragas_branch

        return attach_ragas_branch
    if name == "ContentJudgeEngine":
        from prototipo.evaluation.non_human.content_judge import ContentJudgeEngine

        return ContentJudgeEngine
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
