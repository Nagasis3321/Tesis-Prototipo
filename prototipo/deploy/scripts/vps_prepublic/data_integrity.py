"""Gate de integridad / persistencia vía API admin (sin SSH).

Comprueba conteos, huérfanos, IDs únicos, completitud compare/choice/likert
y exports parseables. El candado de “el dato no pierde valor”.
"""

from __future__ import annotations

import argparse
import csv
import io
import json
import os
import sys
import time
from pathlib import Path
from typing import Any

_HERE = Path(__file__).resolve().parent
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))

from _http import (  # noqa: E402
    DEFAULT_BASE,
    DEFAULT_TIMEOUT,
    http_json,
    http_text,
    load_admin_env_files,
    login_admin,
)

SCHEMA_DATASET = "tesis.lab.dataset.v1"
# Métricas que no deben ser null en brazos revelados / traces de compare.
KEY_METRICS = (
    "retrieve_ms",
    "reduce_ms",
    "llm_ms",
    "tokens_received",
    "tokens_reduced_to",
)


def fetch_tables(base: str, token: str) -> dict[str, Any]:
    code, body, _w = http_json(
        "GET", f"{base.rstrip('/')}/v1/lab/data/tables", token=token, timeout=60.0
    )
    if code != 200 or not isinstance(body, dict):
        raise RuntimeError(f"data/tables HTTP {code}")
    return body


def fetch_dataset(base: str, token: str, timeout: float = DEFAULT_TIMEOUT) -> dict[str, Any]:
    code, raw, _w = http_text(
        "GET",
        f"{base.rstrip('/')}/v1/lab/export/dataset.json",
        token=token,
        timeout=timeout,
    )
    if code != 200:
        raise RuntimeError(f"export/dataset.json HTTP {code}")
    try:
        data = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise RuntimeError(f"dataset.json no parseable: {exc}") from exc
    if not isinstance(data, dict):
        raise RuntimeError("dataset.json no es un objeto")
    return data


def fetch_csv(base: str, token: str, name: str) -> tuple[list[str], list[dict[str, str]]]:
    path = {
        "trazas": "/v1/lab/export/trazas.csv",
        "respuestas": "/v1/lab/export/respuestas.csv",
        "usuarios": "/v1/lab/export/usuarios.csv",
    }[name]
    code, raw, _w = http_text("GET", f"{base.rstrip('/')}{path}", token=token, timeout=120.0)
    if code != 200:
        raise RuntimeError(f"export/{name}.csv HTTP {code}")
    reader = csv.DictReader(io.StringIO(raw))
    rows = list(reader)
    return list(reader.fieldnames or []), rows


def fetch_audit(base: str, token: str, limit: int = 100) -> list[dict[str, Any]]:
    code, body, _w = http_json(
        "GET",
        f"{base.rstrip('/')}/v1/lab/data/audit?limit={limit}",
        token=token,
        timeout=60.0,
    )
    if code != 200 or not isinstance(body, dict):
        return []
    audit = body.get("audit") or []
    return audit if isinstance(audit, list) else []


def _counts(tables: dict[str, Any]) -> dict[str, int]:
    raw = tables.get("counts") or {}
    out: dict[str, int] = {}
    if isinstance(raw, dict):
        for k, v in raw.items():
            try:
                out[str(k)] = int(v)
            except (TypeError, ValueError):
                continue
    return out


def _delta(before: dict[str, int], after: dict[str, int]) -> dict[str, int]:
    keys = set(before) | set(after)
    return {k: after.get(k, 0) - before.get(k, 0) for k in sorted(keys)}


def _index_stress_ops(stress: dict[str, Any]) -> dict[str, Any]:
    """Extrae operaciones OK del reporte de stress para cruzar con el dataset."""
    pids: set[str] = set()
    compare_msgs: list[dict[str, Any]] = []
    for w in stress.get("workers") or []:
        pid = w.get("participant_id")
        if pid:
            pids.add(str(pid))
        for t in w.get("turns") or []:
            if not t.get("ok"):
                continue
            compare_msgs.append(
                {
                    "participant_id": str(pid) if pid else None,
                    "message": t.get("message") or t.get("question"),
                    "question": t.get("question"),
                    "conversation_id": t.get("conversation_id"),
                    "choice": t.get("choice"),
                    "technique_id": t.get("technique_id"),
                }
            )
    return {
        "participant_ids": sorted(pids),
        "expected_participants": len(pids),
        "expected_ok_turns": len(compare_msgs),
        "ok_turns": compare_msgs,
    }


def check_integrity(
    *,
    base: str,
    token: str | None = None,
    before_tables: dict[str, Any] | None = None,
    after_tables: dict[str, Any] | None = None,
    stress: dict[str, Any] | None = None,
    dataset: dict[str, Any] | None = None,
    durable_sleep_s: float = 0.0,
) -> dict[str, Any]:
    load_admin_env_files()
    base = base.rstrip("/")
    tok = token or login_admin(base)
    findings: list[dict[str, Any]] = []
    losses: list[dict[str, Any]] = []

    def fail(check: str, detail: str, **extra: Any) -> None:
        findings.append({"check": check, "ok": False, "detail": detail, **extra})

    def ok(check: str, detail: str = "", **extra: Any) -> None:
        findings.append({"check": check, "ok": True, "detail": detail, **extra})

    before = _counts(before_tables or {})
    after_body = after_tables or fetch_tables(base, tok)
    after = _counts(after_body)
    deltas = _delta(before, after) if before else {}

    ops = _index_stress_ops(stress or {})
    expected_parts = int(ops["expected_participants"])
    expected_turns = int(ops["expected_ok_turns"])

    # 1) Conteos coherentes
    if before:
        neg = {k: v for k, v in deltas.items() if v < 0}
        if neg:
            fail("counts_non_negative", f"deltas negativos: {neg}")
        else:
            ok("counts_non_negative", "sin deltas negativos")
        d_parts = deltas.get("lab_participants", 0)
        d_traces = deltas.get("lab_traces", 0)
        if expected_parts and d_parts < expected_parts:
            fail(
                "counts_participants_delta",
                f"delta lab_participants={d_parts} < expected={expected_parts}",
            )
        else:
            ok(
                "counts_participants_delta",
                f"delta lab_participants={d_parts} expected>={expected_parts}",
            )
        # Cada compare genera varias traces (brazos); exigir al menos 1 por turno OK.
        if expected_turns and d_traces < expected_turns:
            fail(
                "counts_traces_delta",
                f"delta lab_traces={d_traces} < expected_turns={expected_turns}",
            )
        else:
            ok(
                "counts_traces_delta",
                f"delta lab_traces={d_traces} expected_turns>={expected_turns}",
            )
    else:
        ok("counts_baseline_skipped", "sin baseline; solo snapshot after")

    # 2–4) Dataset
    ds = dataset or fetch_dataset(base, tok)
    schema = ds.get("schema")
    if schema != SCHEMA_DATASET:
        fail("dataset_schema", f"schema={schema!r} esperado={SCHEMA_DATASET}")
    else:
        ok("dataset_schema", SCHEMA_DATASET)

    participants = ds.get("participants") or []
    traces = ds.get("traces") or []
    feedback = ds.get("feedback") or []
    compare_runs = ds.get("compare_runs") or []
    compare_choices = ds.get("compare_choices") or []
    if not isinstance(participants, list) or not isinstance(traces, list):
        fail("dataset_shape", "participants/traces no son listas")
        participants = []
        traces = []

    pid_set = {
        str(p.get("id"))
        for p in participants
        if isinstance(p, dict) and p.get("id")
    }
    tid_list = [str(t.get("id")) for t in traces if isinstance(t, dict) and t.get("id")]
    tid_set = set(tid_list)

    # IDs únicos
    if len(pid_set) != len([p for p in participants if isinstance(p, dict) and p.get("id")]):
        fail("unique_participant_ids", "hay participant_id duplicados")
    else:
        ok("unique_participant_ids", f"n={len(pid_set)}")
    if len(tid_set) != len(tid_list):
        fail("unique_trace_ids", "hay trace id duplicados")
    else:
        ok("unique_trace_ids", f"n={len(tid_set)}")

    run_ids = [
        str(r.get("id") or r.get("compare_run_id") or r.get("run_id") or "")
        for r in compare_runs
        if isinstance(r, dict)
    ]
    run_ids = [r for r in run_ids if r]
    if run_ids and len(set(run_ids)) != len(run_ids):
        fail("unique_compare_run_ids", "hay compare_run id duplicados")
    else:
        ok("unique_compare_run_ids", f"n={len(run_ids)}")

    # Sin huérfanos
    orphan_traces = [
        str(t.get("id"))
        for t in traces
        if isinstance(t, dict)
        and t.get("participant_id")
        and str(t.get("participant_id")) not in pid_set
    ]
    if orphan_traces:
        fail(
            "orphan_traces",
            f"{len(orphan_traces)} traces sin participant",
            sample=orphan_traces[:10],
        )
    else:
        ok("orphan_traces", "0 huérfanos")

    orphan_fb = []
    for row in feedback:
        if not isinstance(row, dict):
            continue
        pid = row.get("participant_id")
        if pid and str(pid) not in pid_set:
            orphan_fb.append(str(pid))
    if orphan_fb:
        fail("orphan_feedback", f"{len(orphan_fb)} feedback huérfanos", sample=orphan_fb[:10])
    else:
        ok("orphan_feedback", "0 huérfanos")

    # Completitud: operaciones OK del stress deben aparecer enlazadas
    by_pid_query: dict[tuple[str, str], list[dict[str, Any]]] = {}
    for t in traces:
        if not isinstance(t, dict):
            continue
        pid = str(t.get("participant_id") or "")
        q = str(t.get("query") or "")
        if not pid or not q:
            continue
        by_pid_query.setdefault((pid, q), []).append(t)

    for op in ops["ok_turns"]:
        pid = str(op.get("participant_id") or "")
        msg = str(op.get("message") or "")
        q = str(op.get("question") or "")
        if pid and pid not in pid_set:
            losses.append(
                {
                    "kind": "missing_participant",
                    "participant_id": pid,
                    "message": msg[:120],
                }
            )
            continue
        matched = by_pid_query.get((pid, msg)) or by_pid_query.get((pid, q)) or []
        # Fallback: query contiene el marcador de oleada
        if not matched and msg:
            matched = [
                t
                for (pp, qq), rows in by_pid_query.items()
                if pp == pid and (msg in qq or qq in msg)
                for t in rows
            ]
        if not matched:
            losses.append(
                {
                    "kind": "missing_traces",
                    "participant_id": pid,
                    "message": msg[:120],
                    "conversation_id": op.get("conversation_id"),
                }
            )
            continue
        # Valor de investigación: answer no vacío + choice enlazada
        empty_answer = [
            str(t.get("id"))
            for t in matched
            if not str(t.get("answer") or "").strip()
        ]
        if empty_answer:
            losses.append(
                {
                    "kind": "empty_answer",
                    "participant_id": pid,
                    "trace_ids": empty_answer[:5],
                }
            )
        choice = str(op.get("choice") or "").strip().upper()
        has_choice = any(
            str(t.get("compare_choice") or "").strip().upper() == choice
            or (t.get("eval_kind") == "compare" and t.get("compare_choice"))
            for t in matched
        )
        # También aceptar ledger compare_choices
        if not has_choice and isinstance(compare_choices, list):
            cid = op.get("conversation_id")
            for row in compare_choices:
                if not isinstance(row, dict):
                    continue
                if cid is not None and row.get("conversation_id") == cid:
                    has_choice = True
                    break
                if str(row.get("participant_id") or "") == pid and str(
                    row.get("choice") or ""
                ).upper() == choice:
                    has_choice = True
                    break
        if choice and not has_choice:
            losses.append(
                {
                    "kind": "missing_choice_link",
                    "participant_id": pid,
                    "choice": choice,
                    "conversation_id": op.get("conversation_id"),
                    "message": msg[:120],
                }
            )
        # Likert: overall / likert en alguna trace del mismo query
        has_likert = any(
            isinstance(t.get("likert"), dict)
            or t.get("likert_overall") is not None
            or (isinstance(t.get("likert"), dict) and t["likert"].get("overall") is not None)
            for t in matched
        )
        if not has_likert:
            # a veces likert viaja en otra fila del mismo participant+query_id
            qids = {t.get("query_id") for t in matched if t.get("query_id")}
            siblings = [
                t
                for t in traces
                if isinstance(t, dict)
                and str(t.get("participant_id") or "") == pid
                and (t.get("query_id") in qids or str(t.get("query") or "") in (msg, q))
            ]
            has_likert = any(
                isinstance(t.get("likert"), dict) or t.get("likert_overall") is not None
                for t in siblings
            )
        if not has_likert:
            losses.append(
                {
                    "kind": "missing_likert_link",
                    "participant_id": pid,
                    "message": msg[:120],
                }
            )
        # Métricas clave no null en al menos un brazo
        metric_ok = False
        for t in matched:
            if all(t.get(k) is not None for k in KEY_METRICS):
                metric_ok = True
                break
        if not metric_ok:
            losses.append(
                {
                    "kind": "null_metrics",
                    "participant_id": pid,
                    "message": msg[:120],
                }
            )

    if losses:
        fail(
            "research_value_complete",
            f"{len(losses)} pérdidas de valor / enlaces",
            sample=losses[:20],
        )
    else:
        ok(
            "research_value_complete",
            f"0 pérdidas sobre {expected_turns} turns OK",
        )

    # 5) Exports CSV parseables + filas suficientes
    csv_checks: dict[str, Any] = {}
    for name in ("trazas", "usuarios", "respuestas"):
        try:
            headers, rows = fetch_csv(base, tok, name)
            csv_checks[name] = {"ok": True, "rows": len(rows), "headers_n": len(headers)}
            if name == "trazas" and expected_turns and len(rows) < expected_turns:
                # dataset global puede ser >= ; si baseline existía, el total debe crecer
                if before and after.get("lab_traces", 0) >= before.get("lab_traces", 0) + expected_turns:
                    pass
                elif len(rows) < expected_turns:
                    fail(
                        f"csv_{name}_rows",
                        f"filas={len(rows)} < expected_turns={expected_turns}",
                    )
                    continue
            if name == "usuarios" and expected_parts and len(rows) < expected_parts:
                fail(
                    f"csv_{name}_rows",
                    f"filas={len(rows)} < expected_participants={expected_parts}",
                )
                continue
            ok(f"csv_{name}_parseable", f"rows={len(rows)}")
        except Exception as exc:
            csv_checks[name] = {"ok": False, "error": str(exc)[:200]}
            fail(f"csv_{name}_parseable", str(exc)[:200])

    # Marcadores de oleada en profile (scope / last_name) si hay wave_id
    wave_id = (stress or {}).get("wave_id")
    if wave_id:
        tag = wave_id[-8:]
        by_id = {
            str(p.get("id")): p
            for p in participants
            if isinstance(p, dict) and p.get("id")
        }
        wave_hits = 0
        for pid in ops["participant_ids"]:
            p = by_id.get(str(pid))
            if not p:
                continue
            profile = p.get("profile") if isinstance(p.get("profile"), dict) else {}
            scope = str(p.get("scope") or profile.get("scope") or "")
            last = str(p.get("last_name") or profile.get("last_name") or "")
            first = str(p.get("first_name") or profile.get("first_name") or "")
            blob = json.dumps(p, ensure_ascii=False)
            if (
                wave_id in scope
                or tag in last
                or first.startswith("Wave")
                or wave_id in blob
            ):
                wave_hits += 1
        if not ops["participant_ids"]:
            ok("wave_participants_visible", "sin pids de stress; skip estricto")
        elif wave_hits < expected_parts:
            fail(
                "wave_participants_visible",
                f"solo {wave_hits}/{expected_parts} participants con marca de oleada",
            )
        else:
            ok("wave_participants_visible", f"hits={wave_hits}")

    # 6) Auditoría (sanity)
    audit = fetch_audit(base, tok, limit=80)
    if not audit:
        # no bloquea solo: warning como fail suave? Plan dice sanity, no único criterio.
        ok("audit_present", "vacío o no disponible (sanity)")
    else:
        ok("audit_present", f"n={len(audit)}")

    durable = None
    if durable_sleep_s > 0:
        time.sleep(durable_sleep_s)
        again = _counts(fetch_tables(base, tok))
        durable = {
            "after": after,
            "again": again,
            "stable": all(again.get(k, 0) >= after.get(k, 0) for k in after),
        }
        if not durable["stable"]:
            fail("durable_counts", f"conteos bajaron tras {durable_sleep_s}s", durable=durable)
        else:
            ok("durable_counts", f"estable tras {durable_sleep_s}s")

    passed = all(f.get("ok") for f in findings)
    return {
        "ok": passed,
        "verdict": "PASS" if passed else "FAIL",
        "before_counts": before,
        "after_counts": after,
        "deltas": deltas,
        "expected_participants": expected_parts,
        "expected_ok_turns": expected_turns,
        "findings": findings,
        "losses": losses,
        "csv": csv_checks,
        "durable": durable,
        "dataset_n_participants": len(participants),
        "dataset_n_traces": len(traces),
        "tables_ok": bool(after_body.get("ok")),
    }


def main() -> int:
    p = argparse.ArgumentParser(description="Gate de integridad lab vía API admin")
    p.add_argument("--base", default=os.environ.get("TESIS_API_BASE", DEFAULT_BASE))
    p.add_argument(
        "--stress-report",
        default=None,
        help="JSON de stress_wave para cruzar ops OK con el dataset",
    )
    p.add_argument("--before", default=None, help="JSON previo de data/tables")
    p.add_argument("--durable-sleep", type=float, default=0.0)
    p.add_argument(
        "--out",
        default=str(_HERE / "last_integrity_report.json"),
    )
    args = p.parse_args()
    load_admin_env_files()
    try:
        token = login_admin(args.base)
        before = None
        if args.before:
            before = json.loads(Path(args.before).read_text(encoding="utf-8"))
        stress = None
        if args.stress_report:
            stress = json.loads(Path(args.stress_report).read_text(encoding="utf-8"))
        report = check_integrity(
            base=args.base,
            token=token,
            before_tables=before,
            stress=stress,
            durable_sleep_s=args.durable_sleep,
        )
    except Exception as exc:
        print(f"FAIL: {exc}", file=sys.stderr)
        return 2
    Path(args.out).write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(f"veredicto: {report['verdict']}")
    print(f"reporte: {args.out}")
    bad = [f for f in report["findings"] if not f.get("ok")]
    for f in bad[:15]:
        print(f"  - {f['check']}: {f.get('detail')}")
    return 0 if report.get("ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())
