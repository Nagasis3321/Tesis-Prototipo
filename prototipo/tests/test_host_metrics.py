"""Budgets, timeline y CSV de host metrics (sin Docker real)."""

from __future__ import annotations

from prototipo.http.loki_client import build_corr_timeline, rows_to_csv
from prototipo.ops.budgets import annotate_budget
from prototipo.ops.host_metrics import rows_to_csv as host_csv


def test_annotate_budget_near_ceiling():
    row = annotate_budget(
        {
            "container": "tesis-worker-summarization",
            "cpu_pct": 320.0,  # > 85% de 3.5 cores * 100
            "mem_used_mb": 100.0,
        }
    )
    assert row["budget_cpus"] == 3.5
    assert row["near_ceiling"] is True


def test_build_corr_timeline_gaps():
    rows = [
        {
            "timestamp": "2026-01-01T00:00:00Z",
            "compose_service": "api",
            "phase": "",
            "duration_ms": "10",
            "msg": "start",
        },
        {
            "timestamp": "2026-01-01T00:00:01.500Z",
            "compose_service": "worker-s4-a",
            "phase": "S4",
            "duration_ms": "200",
            "family": "s4",
            "msg": "retrieve",
        },
    ]
    tl = build_corr_timeline(rows)
    assert tl["count"] == 2
    assert tl["wall_ms"] == 1500
    assert tl["hops"][1]["gap_ms"] == 1500


def test_ops_csv_includes_duration():
    csv = rows_to_csv(
        [
            {
                "timestamp": "2026-01-01T00:00:00Z",
                "compose_service": "api",
                "role": "api",
                "family": "",
                "container": "tesis-api",
                "level": "INFO",
                "corr_id": "c1",
                "job_id": "j1",
                "phase": "S4",
                "method": "retrieve",
                "duration_ms": "42",
                "queue_wait_ms": "5",
                "ttft_ms": "",
                "technique": "",
                "logger": "t",
                "msg": "ok",
                "line": "{}",
            }
        ],
        format="compact",
        window_label="1h",
    )
    assert "duration_ms" in csv
    assert "42" in csv


def test_host_csv_meta():
    body = host_csv(
        [
            {
                "ts": "2026-01-01T00:00:00Z",
                "host": {"load1": 1.2, "mem_pct": 40, "mem_used_mb": 1000, "disk_pct": 20},
                "containers": [
                    {
                        "compose_service": "api",
                        "cpu_pct": 10,
                        "mem_pct": 20,
                        "mem_used_mb": 500,
                        "budget_cpus": 3,
                        "budget_mem_gb": 6,
                        "near_ceiling": False,
                    }
                ],
            }
        ],
        window_label="1h",
    )
    assert body.startswith("# window=1h")
    assert "compose_service" in body
    assert "api" in body
