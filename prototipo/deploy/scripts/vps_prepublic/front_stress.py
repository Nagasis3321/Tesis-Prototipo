"""Estrés del frontend (nginx + Angular SPA) y del proxy /api.

Simula navegadores concurrentes: index, bundles JS/CSS, rutas SPA y health vía nginx.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Any
from urllib.parse import urljoin, urlparse

_HERE = Path(__file__).resolve().parent
if str(_HERE) not in sys.path:
    sys.path.insert(0, str(_HERE))

from _http import (  # noqa: E402
    DEFAULT_TIMEOUT,
    DEFAULT_WEB,
    http_bytes,
    http_json,
    percentile,
    web_origin_from_api_base,
)

SPA_ROUTES = (
    "/",
    "/participante/ficha",
    "/participante/consentimiento",
    "/participante/chat",
    "/participante/resumen",
    "/participante/feedback",
    "/administracion/login",
)

_ASSET_RE = re.compile(
    r"""(?:src|href)=["']([^"']+\.(?:js|css|ico|woff2?|png|svg))["']""",
    re.IGNORECASE,
)


def _discover_assets(web: str, index_html: str) -> list[str]:
    found: list[str] = []
    seen: set[str] = set()
    for match in _ASSET_RE.finditer(index_html or ""):
        rel = match.group(1).strip()
        if not rel or rel.startswith("data:"):
            continue
        abs_url = urljoin(web.rstrip("/") + "/", rel.lstrip("/"))
        # Solo same-origin
        if urlparse(abs_url).netloc != urlparse(web).netloc:
            continue
        if abs_url in seen:
            continue
        seen.add(abs_url)
        found.append(abs_url)
    return found[:40]


def _hit(url: str, *, accept: str, timeout: float) -> dict[str, Any]:
    code, body, wall, ctype = http_bytes(
        "GET", url, accept=accept, timeout=timeout
    )
    return {
        "url": url,
        "status": code,
        "wall_ms": wall,
        "bytes": len(body),
        "content_type": ctype.split(";")[0].strip() if ctype else "",
        "ok": 200 <= code < 400,
    }


def front_worker(
    *,
    web: str,
    worker_i: int,
    rounds: int,
    timeout: float,
    include_proxy_health: bool,
) -> dict[str, Any]:
    web = web.rstrip("/")
    out: dict[str, Any] = {
        "worker": worker_i,
        "ok": False,
        "hits": [],
        "errors": [],
    }
    # 1) Shell Angular
    index = _hit(f"{web}/", accept="text/html,application/xhtml+xml", timeout=timeout)
    out["hits"].append(index)
    html = ""
    if index.get("ok"):
        # re-fetch as text for asset discovery (already have bytes via second call if needed)
        code, raw, wall, ctype = http_bytes(
            "GET", f"{web}/", accept="text/html", timeout=timeout
        )
        try:
            html = raw.decode("utf-8", errors="replace")
        except Exception:
            html = ""
        if not index.get("bytes"):
            index["bytes"] = len(raw)
            index["wall_ms"] = wall
            index["status"] = code
            index["content_type"] = ctype
    else:
        out["errors"].append(f"index HTTP {index.get('status')}")

    assets = _discover_assets(web, html)
    for asset_url in assets:
        hit = _hit(asset_url, accept="*/*", timeout=min(timeout, 60.0))
        out["hits"].append(hit)
        if not hit["ok"]:
            out["errors"].append(f"asset {hit['status']} {asset_url[-60:]}")

    # 2) Rutas SPA (try_files → index.html)
    for _ in range(max(1, rounds)):
        for route in SPA_ROUTES:
            hit = _hit(
                f"{web}{route}",
                accept="text/html,application/xhtml+xml",
                timeout=timeout,
            )
            out["hits"].append(hit)
            if not hit["ok"]:
                out["errors"].append(f"spa {hit['status']} {route}")

        if include_proxy_health:
            # Mismo camino que el browser: /api/v1/health a través de nginx
            t0 = time.perf_counter()
            code, body, wall = http_json(
                "GET", f"{web}/api/v1/health", timeout=min(timeout, 30.0)
            )
            ok = code == 200 and isinstance(body, dict) and body.get("ok")
            out["hits"].append(
                {
                    "url": f"{web}/api/v1/health",
                    "status": code,
                    "wall_ms": wall or int((time.perf_counter() - t0) * 1000),
                    "bytes": 0,
                    "content_type": "application/json",
                    "ok": bool(ok),
                }
            )
            if not ok:
                out["errors"].append(f"proxy_health HTTP {code}")

    hits_ok = sum(1 for h in out["hits"] if h.get("ok"))
    out["ok"] = hits_ok == len(out["hits"]) and bool(out["hits"])
    out["hits_ok"] = hits_ok
    out["hits_total"] = len(out["hits"])
    out["assets_n"] = len(assets)
    return out


def summarize_front(
    workers: list[dict[str, Any]], *, elapsed_s: float, concurrency: int
) -> dict[str, Any]:
    hits = [h for w in workers for h in (w.get("hits") or [])]
    walls = sorted(float(h["wall_ms"]) for h in hits if isinstance(h.get("wall_ms"), int))
    ok_n = sum(1 for h in hits if h.get("ok"))
    total = len(hits)
    err_rate = 0.0 if total == 0 else 1.0 - (ok_n / total)
    return {
        "concurrency": concurrency,
        "workers_ok": sum(1 for w in workers if w.get("ok")),
        "hits_ok": ok_n,
        "hits_total": total,
        "error_rate": round(err_rate, 4),
        "elapsed_s": round(elapsed_s, 2),
        "rps_effective": round(ok_n / elapsed_s, 3) if elapsed_s > 0 else None,
        "p50_ms": percentile(walls, 50),
        "p95_ms": percentile(walls, 95),
        "p99_ms": percentile(walls, 99),
        "bytes_total": sum(int(h.get("bytes") or 0) for h in hits),
        "errors_sample": [e for w in workers for e in (w.get("errors") or [])][:40],
    }


def run_front_stress(
    *,
    web: str,
    concurrency: int,
    rounds: int = 2,
    timeout: float = 60.0,
    include_proxy_health: bool = True,
) -> dict[str, Any]:
    web = web.rstrip("/")
    concurrency = max(1, int(concurrency))
    rounds = max(1, int(rounds))
    print(
        f"=== Front stress web={web} concurrency={concurrency} rounds={rounds} ==="
    )
    t0 = time.perf_counter()
    workers: list[dict[str, Any]] = []
    with ThreadPoolExecutor(max_workers=concurrency) as pool:
        futs = [
            pool.submit(
                front_worker,
                web=web,
                worker_i=i + 1,
                rounds=rounds,
                timeout=timeout,
                include_proxy_health=include_proxy_health,
            )
            for i in range(concurrency)
        ]
        for fut in as_completed(futs):
            try:
                workers.append(fut.result())
            except Exception as exc:
                workers.append(
                    {
                        "worker": -1,
                        "ok": False,
                        "hits": [],
                        "errors": [f"front_exc {type(exc).__name__}: {exc}"[:200]],
                    }
                )
    elapsed = time.perf_counter() - t0
    workers.sort(key=lambda w: int(w.get("worker") or 0))
    summary = summarize_front(workers, elapsed_s=elapsed, concurrency=concurrency)
    print(
        f"front: hits_ok={summary['hits_ok']}/{summary['hits_total']} "
        f"err_rate={summary['error_rate']} "
        f"p50={summary['p50_ms']} p95={summary['p95_ms']} "
        f"elapsed={summary['elapsed_s']}s"
    )
    return {
        "web": web,
        "rounds": rounds,
        "summary": summary,
        "workers": workers,
    }


def main() -> int:
    p = argparse.ArgumentParser(description="Estrés frontend (nginx/Angular)")
    p.add_argument("--web", default=os.environ.get("TESIS_WEB_BASE", DEFAULT_WEB))
    p.add_argument("--api-base", default=None, help="Si se pasa, deriva --web")
    p.add_argument("--concurrency", type=int, default=30)
    p.add_argument("--rounds", type=int, default=2)
    p.add_argument("--timeout", type=float, default=60.0)
    p.add_argument("--out", default=str(_HERE / "last_front_report.json"))
    args = p.parse_args()
    web = web_origin_from_api_base(args.api_base or "", override=args.web)
    if args.api_base and not args.web:
        web = web_origin_from_api_base(args.api_base)
    report = run_front_stress(
        web=web,
        concurrency=args.concurrency,
        rounds=args.rounds,
        timeout=args.timeout,
    )
    Path(args.out).write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(f"reporte: {args.out}")
    summary = report.get("summary") or {}
    err = float(summary["error_rate"]) if "error_rate" in summary else 1.0
    return 0 if err <= 0.05 else 1


if __name__ == "__main__":
    raise SystemExit(main())
