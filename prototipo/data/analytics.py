"""Información extra a partir del ledger: preferencias, cupos, consultas calientes."""

from __future__ import annotations

from typing import Any

from prototipo.data.ledger import ensure_ledger, query_hash


def _mean(xs: list[float]) -> float | None:
    return round(sum(xs) / len(xs), 4) if xs else None


def pairwise_preferences(ledger: dict[str, Any]) -> list[dict[str, Any]]:
    counts: dict[tuple[str, str], int] = {}
    for run in ledger.get("compare_runs") or []:
        winner = run.get("winner_id")
        if not winner:
            continue
        others = [
            arm.get("technique_id")
            for arm in (run.get("arms") or [])
            if arm.get("technique_id") and arm.get("technique_id") != winner
        ]
        for other in others:
            key = (str(winner), str(other))
            counts[key] = counts.get(key, 0) + 1
    out = [
        {"winner": a, "loser": b, "n": n}
        for (a, b), n in sorted(counts.items(), key=lambda item: (-item[1], item[0]))
    ]
    return out


def hottest_queries(ledger: dict[str, Any], limit: int = 8) -> list[dict[str, Any]]:
    rows = list((ledger.get("query_index") or {}).values())
    rows.sort(key=lambda row: int(row.get("n_hits") or 0), reverse=True)
    return rows[:limit]


def technique_balance(ledger: dict[str, Any]) -> list[dict[str, Any]]:
    rows = list((ledger.get("technique_ledger") or {}).values())
    out: list[dict[str, Any]] = []
    for row in sorted(rows, key=lambda item: str(item.get("method_id") or "")):
        shown = int(row.get("n_shown") or 0)
        selected = int(row.get("n_selected") or 0)
        out.append(
            {
                **row,
                "select_rate": round(selected / shown, 4) if shown else None,
            }
        )
    return out


def quota_pressure(ledger: dict[str, Any], limit: int = 12) -> list[dict[str, Any]]:
    rows = list((ledger.get("client_quotas") or {}).values())
    rows.sort(key=lambda row: int(row.get("n_responses") or 0), reverse=True)
    return rows[:limit]


def latency_by_technique(ledger: dict[str, Any]) -> list[dict[str, Any]]:
    buckets: dict[str, list[float]] = {}
    for run in ledger.get("compare_runs") or []:
        for arm in run.get("arms") or []:
            method_id = str(arm.get("technique_id") or "identity")
            latency = arm.get("latency_ms")
            if isinstance(latency, (int, float)):
                buckets.setdefault(method_id, []).append(float(latency))
    return [
        {
            "method_id": method_id,
            "n": len(xs),
            "latency_mean_ms": round(sum(xs) / len(xs)) if xs else None,
            "latency_max_ms": round(max(xs)) if xs else None,
        }
        for method_id, xs in sorted(buckets.items())
    ]


def build_insights(state: dict[str, Any]) -> dict[str, Any]:
    ledger = ensure_ledger(state)
    cache_stats = ledger.get("cache_stats") or {}
    hits = int(cache_stats.get("hits") or 0)
    misses = int(cache_stats.get("misses") or 0)
    total = hits + misses
    hottest = hottest_queries(ledger)
    return {
        "revision": int(ledger.get("revision") or 0),
        "n_compare_runs": len(ledger.get("compare_runs") or []),
        "n_compare_choices": len(ledger.get("compare_choices") or []),
        "n_pending_blind": len(ledger.get("pending_blind") or {}),
        "n_indexed_queries": len(ledger.get("query_index") or {}),
        "cache_hit_rate": round(hits / total, 4) if total else None,
        "cache_hits": hits,
        "cache_misses": misses,
        "pairwise": pairwise_preferences(ledger),
        "hottest_queries": hottest,
        "techniques": technique_balance(ledger),
        "quota_leaders": quota_pressure(ledger),
        "latency": latency_by_technique(ledger),
        "repeated_gold": [
            row for row in hottest if int(row.get("n_hits") or 0) >= 2
        ],
        "query_hash_sample": query_hash(hottest[0]["text"]) if hottest else None,
    }
