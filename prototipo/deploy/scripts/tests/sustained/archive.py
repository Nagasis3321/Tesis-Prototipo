"""Archivo comparable de runs de estrés sostenido (KVM8).

Estructura:
  results/
    index.json          # últimas N corridas, métricas alineadas
    COMPARE.md          # tabla humana
    runs/<run_id>/
      summary.json      # métricas comparables (sin raw results)
      report.md
      full.json         # reporte completo (opcional; puede ser grande)

Uso:
  py -3 prototipo/deploy/scripts/tests/sustained/archive.py rebuild
"""

from __future__ import annotations

import argparse
import json
import re
import shutil
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

_HERE = Path(__file__).resolve().parent
RESULTS_DIR = _HERE / "results"
RUNS_DIR = RESULTS_DIR / "runs"
INDEX_JSON = RESULTS_DIR / "index.json"
COMPARE_MD = RESULTS_DIR / "COMPARE.md"
KEEP_N = 5
SCHEMA = "tesis.prepublic.sustained_summary.v1"


def _host_slice(host: dict[str, Any] | None) -> dict[str, Any]:
    h = host or {}
    return {
        "enabled": h.get("enabled"),
        "ncpu": h.get("ncpu"),
        "cpu_norm_p50": h.get("cpu_norm_p50"),
        "cpu_norm_p95": h.get("cpu_norm_p95"),
        "cpu_norm_max": h.get("cpu_norm_max_seen"),
        "cpu_pct_p95": h.get("cpu_pct_p95"),
        "cpu_pct_max": h.get("cpu_pct_max_seen"),
        "mem_pct_p95": h.get("mem_pct_p95"),
        "mem_pct_max": h.get("mem_pct_max_seen"),
        "n_samples": h.get("n_samples"),
    }


def _tech_compact(techniques: dict[str, Any] | None) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for tid, stats in (techniques or {}).items():
        red = stats.get("reduce_ms") or {}
        ret = stats.get("retrieve_ms") or {}
        llm = stats.get("llm_ms") or {}
        ans = stats.get("answer_from_t0_ms") or {}
        out[tid] = {
            "n": red.get("n") or ret.get("n"),
            "reduce_p50": red.get("p50"),
            "reduce_p95": red.get("p95"),
            "retrieve_p50": ret.get("p50"),
            "llm_p50": llm.get("p50"),
            "answer_from_t0_p50": ans.get("p50"),
        }
    return out


def run_id_from_report(report: dict[str, Any], *, fallback: str | None = None) -> str:
    meta = report.get("meta") or {}
    wid = str(meta.get("wave_id") or "").strip()
    m = re.search(r"(\d{8}-\d{6})", wid)
    if m:
        return m.group(1)
    gen = str(report.get("generated_at") or "")
    try:
        dt = datetime.fromisoformat(gen.replace("Z", "+00:00"))
        return dt.astimezone(timezone.utc).strftime("%Y%m%d-%H%M%S")
    except ValueError:
        pass
    if fallback:
        m2 = re.search(r"(\d{8}-\d{6})", fallback)
        if m2:
            return m2.group(1)
        return re.sub(r"[^A-Za-z0-9._-]+", "_", fallback)[:64]
    return datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")


def extract_summary(
    report: dict[str, Any],
    *,
    run_id: str | None = None,
    label: str | None = None,
    source: str | None = None,
) -> dict[str, Any]:
    """Métricas alineadas para comparar corridas (sin raw results)."""
    meta = report.get("meta") or {}
    counts = report.get("counts") or {}
    ft = (report.get("final_times") or {}).get("compare_wall_ms") or {}
    cache = report.get("cache") or {}
    rid = run_id or run_id_from_report(report)
    return {
        "schema": SCHEMA,
        "run_id": rid,
        "label": label or rid,
        "generated_at": report.get("generated_at"),
        "source": source,
        "host_hint": "kvm8" if (_host_slice(report.get("host")).get("ncpu") == 8) else "unknown",
        "stress": {
            "duration_min": meta.get("duration_min"),
            "rate_min": meta.get("rate_min"),
            "rate_max": meta.get("rate_max"),
            "qpm_effective": counts.get("queries_per_min_effective"),
            "scheduled": counts.get("scheduled"),
            "completed": counts.get("completed"),
            "ok": counts.get("ok"),
            "error": counts.get("error"),
            "err_rate": counts.get("err_rate"),
            "by_kind": counts.get("by_kind"),
            "repeat_ratio": meta.get("repeat_ratio"),
            "seed": meta.get("seed"),
            "wave_id": meta.get("wave_id"),
            "base": meta.get("base"),
        },
        "latency_compare_wall_ms": {
            "n": ft.get("n"),
            "mean": ft.get("mean"),
            "p50": ft.get("p50"),
            "p95": ft.get("p95"),
            "max": ft.get("max"),
            "elapsed_s": (report.get("final_times") or {}).get("elapsed_s"),
        },
        "cache": {
            "s5_from_cache_rate": cache.get("s5_from_cache_rate"),
            "s5_from_cache_true": cache.get("s5_from_cache_true"),
            "s5_from_cache_n": cache.get("s5_from_cache_n"),
            "hot_heavy_reduce_first": cache.get("hot_heavy_reduce_ms_first"),
            "hot_heavy_reduce_repeat": cache.get("hot_heavy_reduce_ms_repeat"),
        },
        "host": _host_slice(report.get("host")),
        "techniques": _tech_compact(report.get("techniques")),
        "errors_sample_n": len(report.get("errors_sample") or []),
    }


def _ms(v: Any) -> str:
    if v is None:
        return "—"
    try:
        return f"{float(v) / 1000.0:.1f}s"
    except (TypeError, ValueError):
        return str(v)


def _pct(v: Any) -> str:
    if v is None:
        return "—"
    try:
        return f"{100.0 * float(v):.1f}%"
    except (TypeError, ValueError):
        return str(v)


def _num(v: Any, nd: int = 1) -> str:
    if v is None:
        return "—"
    try:
        return f"{float(v):.{nd}f}"
    except (TypeError, ValueError):
        return str(v)


def _parse_dt(value: Any) -> datetime | None:
    if not value:
        return None
    try:
        return datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except ValueError:
        return None


def format_when(value: Any, *, tz_hours: int = -3) -> str:
    """Fecha/hora local (default ART = UTC-3)."""
    dt = _parse_dt(value)
    if dt is None:
        return "—"
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    local = dt.astimezone(timezone(timedelta(hours=tz_hours)))
    return local.strftime("%Y-%m-%d %H:%M")


def render_compare_md(summaries: list[dict[str, Any]]) -> str:
    now_art = format_when(datetime.now(timezone.utc).isoformat())
    lines = [
        "# Comparación — estrés sostenido (KVM8)",
        "",
        f"Últimas **{len(summaries)}** corridas (más reciente primero). "
        f"Schema `{SCHEMA}`. Retención: {KEEP_N}.",
        f"Horarios en **ART (UTC-3)**. Índice regenerado: `{now_art}`.",
        "",
        "| fecha/hora (ART) | run_id | label | min | rate | qpm | ok/tot | err | p50 | p95 | max | S5 cache | mem p95 |",
        "|------------------|--------|-------|-----|------|-----|--------|-----|-----|-----|-----|----------|---------|",
    ]
    for i, s in enumerate(summaries):
        st = s.get("stress") or {}
        lat = s.get("latency_compare_wall_ms") or {}
        cache = s.get("cache") or {}
        host = s.get("host") or {}
        rate = f"{st.get('rate_min')}–{st.get('rate_max')}"
        ok_tot = f"{st.get('ok')}/{st.get('completed')}"
        label = str(s.get("label") or s.get("run_id"))
        if i == 0 and label not in ("actual", "latest", "latest_shortfix"):
            label = f"actual · {label}"
        elif i == 0:
            label = "actual"
        when = format_when(s.get("generated_at"))
        lines.append(
            f"| **{when}** | `{s.get('run_id')}` | {label} | {_num(st.get('duration_min'), 0)} | {rate} | "
            f"{st.get('qpm_effective')} | {ok_tot} | {_pct(st.get('err_rate'))} | "
            f"{_ms(lat.get('p50'))} | {_ms(lat.get('p95'))} | {_ms(lat.get('max'))} | "
            f"{_pct(cache.get('s5_from_cache_rate'))} | {_num(host.get('mem_pct_p95'), 1)} |"
        )
    lines += [
        "",
        "## Cómo leer",
        "",
        "- **fecha/hora**: `generated_at` del reporte, en ART.",
        "- **actual**: primera fila = último run (`last_sustained_15m.*`).",
        "- **rate / qpm**: estrés pedido vs efectivo (consultas/min en la ventana).",
        "- **p50/p95/max**: wall de compare (ms→s en la tabla).",
        "- **S5 cache**: hit rate cross-user misma pregunta.",
        "- Detalle por run: `runs/<run_id>/summary.json` + `report.md`.",
        "",
        "## Score simple (qpm / p50_s), mayor = mejor throughput relativo",
        "",
    ]
    scored: list[tuple[float, str, str]] = []
    for s in summaries:
        st = s.get("stress") or {}
        lat = s.get("latency_compare_wall_ms") or {}
        qpm = st.get("qpm_effective")
        p50 = lat.get("p50")
        err = float(st.get("err_rate") or 0)
        if qpm and p50 and float(p50) > 0:
            score = float(qpm) / (float(p50) / 1000.0)
            if err > 0:
                score *= max(0.0, 1.0 - err)
            scored.append((score, str(s.get("run_id")), format_when(s.get("generated_at"))))
    scored.sort(reverse=True)
    for score, rid, when in scored:
        lines.append(f"- `{when}` `{rid}`: **{score:.3f}**")
    lines.append("")
    return "\n".join(lines)


def write_index(summaries: list[dict[str, Any]]) -> None:
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    payload = {
        "schema": "tesis.prepublic.sustained_index.v1",
        "updated_at": datetime.now(timezone.utc).isoformat(),
        "keep_n": KEEP_N,
        "host_target": "kvm8",
        "runs": summaries,
    }
    INDEX_JSON.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    COMPARE_MD.write_text(render_compare_md(summaries), encoding="utf-8")


def list_run_dirs() -> list[Path]:
    if not RUNS_DIR.is_dir():
        return []
    return sorted(
        [p for p in RUNS_DIR.iterdir() if p.is_dir() and (p / "summary.json").is_file()],
        key=lambda p: p.name,
        reverse=True,
    )


def load_summaries(limit: int | None = KEEP_N) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for d in list_run_dirs():
        out.append(json.loads((d / "summary.json").read_text(encoding="utf-8")))
        if limit is not None and len(out) >= limit:
            break
    return out


def prune_old_runs(keep: int = KEEP_N) -> list[str]:
    removed: list[str] = []
    dirs = list_run_dirs()
    for d in dirs[keep:]:
        shutil.rmtree(d)
        removed.append(d.name)
    return removed


def archive_report(
    report: dict[str, Any],
    *,
    report_md: str | None = None,
    label: str | None = None,
    source: str | None = None,
    keep_full: bool = True,
    keep_n: int = KEEP_N,
) -> dict[str, Any]:
    """Persiste un run, actualiza index/COMPARE y rota a keep_n."""
    rid = run_id_from_report(report, fallback=source)
    run_dir = RUNS_DIR / rid
    run_dir.mkdir(parents=True, exist_ok=True)
    summary = extract_summary(report, run_id=rid, label=label or rid, source=source)
    (run_dir / "summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    if report_md is not None:
        (run_dir / "report.md").write_text(report_md, encoding="utf-8")
    if keep_full:
        # Guardar full sin duplicar si ya existe idéntico no vale la pena; siempre overwrite.
        (run_dir / "full.json").write_text(
            json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
        )
    removed = prune_old_runs(keep=keep_n)
    write_index(load_summaries(limit=keep_n))
    return {"run_id": rid, "dir": str(run_dir), "removed": removed, "summary": summary}


def rebuild_index(keep_n: int = KEEP_N) -> list[dict[str, Any]]:
    prune_old_runs(keep=keep_n)
    summaries = load_summaries(limit=keep_n)
    write_index(summaries)
    return summaries


def _guess_label(path: Path) -> str:
    name = path.name
    if "before_admin" in name:
        return "before_admin"
    if "before_push100" in name:
        return "before_push100"
    if "before_pool" in name:
        return "before_pool"
    if "before_shortfix" in name:
        return "before_shortfix"
    if "before_20261201-165414" in name:
        return "baseline_nov30"
    if name == "last_sustained_15m.json":
        return "latest"
    if "5m" in name:
        return "sustained_5m"
    return path.stem


def migrate_flat_files(*, keep_n: int = KEEP_N) -> dict[str, Any]:
    """Importa los flat last_sustained*.json (excepto duplicados) y deja solo keep_n."""
    candidates: list[tuple[Path, str]] = []
    seen_ids: set[str] = set()
    # Preferir archivos con stamp en el nombre; latest al final para no pisar labels útiles.
    paths = sorted(_HERE.glob("last_sustained*.json"), key=lambda p: p.stat().st_mtime, reverse=True)
    for path in paths:
        if path.name.endswith(".json") and ".before_" not in path.name and path.name != "last_sustained_15m.json":
            # last_sustained_5m u otros
            pass
        try:
            report = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            continue
        rid = run_id_from_report(report, fallback=path.name)
        if rid in seen_ids:
            continue
        seen_ids.add(rid)
        candidates.append((path, _guess_label(path)))

    archived: list[str] = []
    for path, label in candidates:
        report = json.loads(path.read_text(encoding="utf-8"))
        md_path = path.with_suffix(".md")
        md = md_path.read_text(encoding="utf-8") if md_path.is_file() else None
        info = archive_report(
            report,
            report_md=md,
            label=label,
            source=path.name,
            keep_full=True,
            keep_n=10_000,  # prune al final
        )
        archived.append(info["run_id"])

    removed = prune_old_runs(keep=keep_n)
    summaries = rebuild_index(keep_n=keep_n)
    return {"archived_run_ids": archived, "kept": [s["run_id"] for s in summaries], "pruned": removed}


def cleanup_flat_artifacts() -> list[str]:
    """Borra backups flat last_sustained* (deja pointers last_sustained_15m.* al latest)."""
    deleted: list[str] = []
    for path in _HERE.glob("last_sustained*"):
        if path.name in ("last_sustained_15m.json", "last_sustained_15m.md"):
            continue
        path.unlink(missing_ok=True)
        deleted.append(path.name)
    return deleted


def write_results_readme() -> None:
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    text = """# Results — estrés sostenido

Comparaciones históricas del VPS **KVM8**.

## Layout

- `index.json` — últimas N corridas con métricas alineadas
- `COMPARE.md` — tabla + score `qpm / p50_s` (penaliza error)
- `runs/<run_id>/summary.json` — métricas comparables
- `runs/<run_id>/report.md` — informe humano
- `runs/<run_id>/full.json` — reporte crudo completo

Retención por defecto: **5** runs (rota al archivar uno nuevo).

## Regenerar índice

```powershell
py -3 prototipo/deploy/scripts/vps_prepublic/sustained_results.py rebuild
```
"""
    (RESULTS_DIR / "README.md").write_text(text, encoding="utf-8")


def main() -> int:
    p = argparse.ArgumentParser(description="Archivo comparable de sustained stress")
    p.add_argument("cmd", choices=("rebuild", "migrate", "cleanup-flat"))
    p.add_argument("--keep", type=int, default=KEEP_N)
    args = p.parse_args()
    write_results_readme()
    if args.cmd == "migrate":
        info = migrate_flat_files(keep_n=args.keep)
        print(json.dumps(info, ensure_ascii=False, indent=2))
        return 0
    if args.cmd == "cleanup-flat":
        deleted = cleanup_flat_artifacts()
        print(json.dumps({"deleted": deleted}, ensure_ascii=False, indent=2))
        return 0
    summaries = rebuild_index(keep_n=args.keep)
    print(f"index={INDEX_JSON} runs={len(summaries)}")
    for s in summaries:
        print(f"  {s.get('run_id')} label={s.get('label')} qpm={((s.get('stress') or {}).get('qpm_effective'))}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
