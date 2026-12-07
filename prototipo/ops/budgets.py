"""Presupuestos cgroup del lab KVM8 + Admin (espejo de compose)."""

from __future__ import annotations

from typing import Any

# Alineado a docker-compose.kvm8.yml + docker-compose.admin.yml + observability.
SERVICE_BUDGETS: dict[str, dict[str, float]] = {
    "api": {"cpus": 3.0, "mem_gb": 6.0},
    "web": {"cpus": 0.5, "mem_gb": 0.5},
    "postgres": {"cpus": 1.0, "mem_gb": 2.0},
    "redis": {"cpus": 0.5, "mem_gb": 1.0},
    "worker-s4-a": {"cpus": 1.0, "mem_gb": 2.0},
    "worker-s4-b": {"cpus": 1.0, "mem_gb": 2.0},
    "worker-pruning": {"cpus": 1.0, "mem_gb": 3.0},
    "worker-llmlingua": {"cpus": 2.2, "mem_gb": 7.0},
    "worker-summarization": {"cpus": 3.5, "mem_gb": 8.0},
    "loki": {"cpus": 0.5, "mem_gb": 0.75},
    "alloy": {"cpus": 0.3, "mem_gb": 0.25},
    "grafana": {"cpus": 0.25, "mem_gb": 0.25},
}

# Contenedores a muestrear (nombre Docker real en KVM8).
TRACKED_CONTAINERS: tuple[str, ...] = (
    "tesis-api",
    "tesis-web",
    "tesis-postgres",
    "tesis-redis",
    "tesis-worker-s4-a",
    "tesis-worker-s4-b",
    "tesis-worker-pruning",
    "tesis-worker-llmlingua",
    "tesis-worker-summarization",
    "ELMISIO-TESIS-LOKI",
    "ELMISIO-TESIS-ALLOY",
    "ELMISIO-TESIS-GRAFANA",
)

CONTAINER_TO_SERVICE: dict[str, str] = {
    "tesis-api": "api",
    "tesis-web": "web",
    "tesis-postgres": "postgres",
    "tesis-redis": "redis",
    "tesis-worker-s4-a": "worker-s4-a",
    "tesis-worker-s4-b": "worker-s4-b",
    "tesis-worker-pruning": "worker-pruning",
    "tesis-worker-llmlingua": "worker-llmlingua",
    "tesis-worker-summarization": "worker-summarization",
    "ELMISIO-TESIS-LOKI": "loki",
    "ELMISIO-TESIS-ALLOY": "alloy",
    "ELMISIO-TESIS-GRAFANA": "grafana",
}

CEILING_RATIO = 0.85


def budget_for_container(container: str) -> dict[str, float] | None:
    svc = CONTAINER_TO_SERVICE.get(container) or container
    return SERVICE_BUDGETS.get(svc)


def annotate_budget(row: dict[str, Any]) -> dict[str, Any]:
    """Agrega budget + flags near_ceiling a una fila de stats de contenedor."""
    name = str(row.get("container") or "")
    bud = budget_for_container(name)
    out = dict(row)
    if not bud:
        out["budget_cpus"] = None
        out["budget_mem_gb"] = None
        out["near_ceiling"] = False
        return out
    out["budget_cpus"] = bud["cpus"]
    out["budget_mem_gb"] = bud["mem_gb"]
    cpu = row.get("cpu_pct")
    mem_used_mb = row.get("mem_used_mb")
    near = False
    if cpu is not None and bud["cpus"] > 0:
        # docker CPUPerc es suma por núcleo (100% = 1 core).
        near = near or (float(cpu) >= bud["cpus"] * 100.0 * CEILING_RATIO)
    if mem_used_mb is not None and bud["mem_gb"] > 0:
        near = near or (float(mem_used_mb) >= bud["mem_gb"] * 1024.0 * CEILING_RATIO)
    out["near_ceiling"] = bool(near)
    return out
