"""Metadatos de operabilidad: freeze_six + secuencias YAML + catálogo."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

_ROOT = Path(__file__).resolve().parents[2]  # prototipo/
_FREEZE = _ROOT / "evaluation" / "campaign_s5" / "freeze_six.yaml"
_SEQUENCES = _ROOT / "compression" / "sequences"
_CATALOG = _ROOT / "compression" / "catalog" / "methods.yaml"

# Deps auxiliares por método atómico (más allá de CPU/offline).
_AUX_BY_METHOD: dict[str, list[str]] = {
    "identity": [],
    "truncate_chars": [],
    "pruning": ["selective_context_or_offline"],
    "llmlingua2": ["llmlingua2"],
    "summarization": ["summarizer_bart_or_offline"],
    "recomp": ["recomp_or_offline"],
    "rerank": ["cross_encoder_or_offline"],
    "exit": ["exit_or_offline"],
    "cpc": ["cpc_or_offline"],
    "compact": [],
    "longllmlingua": ["longllmlingua"],
}

# Complejidad 1–5 (despliegue): 1 = passthrough/corte; 5 = cascada con 2+ modelos.
_COMPLEXITY_SOLO: dict[str, int] = {
    "identity": 1,
    "truncate_chars": 1,
    "compact": 2,
    "pruning": 2,
    "cpc": 2,
    "exit": 2,
    "recomp": 3,
    "llmlingua2": 3,
    "summarization": 3,
    "rerank": 3,
    "longllmlingua": 4,
}


def _load_yaml(path: Path) -> dict[str, Any]:
    if not path.is_file():
        return {}
    raw = yaml.safe_load(path.read_text(encoding="utf-8"))
    return raw if isinstance(raw, dict) else {}


def freeze_policy_ids() -> list[str]:
    data = _load_yaml(_FREEZE)
    policies = data.get("policies") or []
    ids: list[str] = []
    for row in policies:
        if isinstance(row, dict) and row.get("id"):
            ids.append(str(row["id"]))
    return ids or [
        "identity",
        "truncate_chars",
        "llmlingua2",
        "pruning",
        "rerank_then_llmlingua2",
        "rerank_then_summarization",
    ]


def freeze_roles() -> dict[str, str]:
    data = _load_yaml(_FREEZE)
    out: dict[str, str] = {}
    for row in data.get("policies") or []:
        if isinstance(row, dict) and row.get("id"):
            out[str(row["id"])] = str(row.get("rol") or "")
    return out


def _sequence_path(policy_id: str) -> Path | None:
    candidate = _SEQUENCES / f"{policy_id}.yaml"
    if candidate.is_file():
        return candidate
    return None


def _steps_for(policy_id: str) -> list[str]:
    path = _sequence_path(policy_id)
    if path is None:
        # Técnica sola del catálogo.
        catalog = _load_yaml(_CATALOG).get("methods") or {}
        if policy_id in catalog:
            return [policy_id]
        return [policy_id] if policy_id else []
    data = _load_yaml(path)
    steps = data.get("steps") or []
    methods: list[str] = []
    for step in steps:
        if isinstance(step, dict) and step.get("method"):
            methods.append(str(step["method"]))
    return methods


def operability_row(policy_id: str, *, reduce_ms_mean: float | None = None) -> dict[str, Any]:
    steps = _steps_for(policy_id)
    aux: list[str] = []
    for m in steps:
        for dep in _AUX_BY_METHOD.get(m, []):
            if dep not in aux:
                aux.append(dep)
    n_steps = len(steps)
    if n_steps <= 1:
        complexity = int(_COMPLEXITY_SOLO.get(policy_id, _COMPLEXITY_SOLO.get(steps[0], 3) if steps else 3))
    else:
        complexity = min(5, 2 + n_steps + (1 if len(aux) >= 2 else 0))
    score = complexity
    # Penalizar latencia S5 alta en el score de operabilidad (más alto = peor).
    if reduce_ms_mean is not None and reduce_ms_mean > 200:
        score = min(5, score + 1)
    return {
        "policy_id": policy_id,
        "n_steps": n_steps,
        "steps": steps,
        "aux_models": aux,
        "complexity": complexity,
        "operability_score": score,
        "has_sequence_yaml": _sequence_path(policy_id) is not None,
        "reduce_ms_mean": reduce_ms_mean,
        # El prototipo declara fallback offline en casi todos los motores;
        # marcamos True salvo cascadas que exigen 2+ modelos auxiliares en paper-faithful.
        "reproducible_offline": len(aux) < 2,
        "notes": _notes(policy_id, n_steps, aux),
    }


def _notes(policy_id: str, n_steps: int, aux: list[str]) -> str:
    if policy_id == "identity":
        return "Control C0: cero deps, techo de cobertura."
    if policy_id == "truncate_chars":
        return "Baseline producto: corte ciego, sin modelo auxiliar."
    if n_steps <= 1 and not aux:
        return "Un paso sin modelo auxiliar."
    if n_steps <= 1:
        return f"Un paso; deps: {', '.join(aux)} (con fallback offline en CI)."
    return f"Cascada de {n_steps} pasos; deps: {', '.join(aux) or 'ninguna'}."


def operability_table(
    policy_ids: list[str],
    *,
    reduce_ms_by_id: dict[str, float | None] | None = None,
) -> list[dict[str, Any]]:
    reduce_ms_by_id = reduce_ms_by_id or {}
    roles = freeze_roles()
    rows = []
    for pid in policy_ids:
        row = operability_row(pid, reduce_ms_mean=reduce_ms_by_id.get(pid))
        row["rol"] = roles.get(pid, "")
        rows.append(row)
    return rows
