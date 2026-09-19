"""Probe rápido post paquete B+C: 2 gold × 2 ternas, pregunta nueva."""
from __future__ import annotations

import json
import time
import urllib.error
import urllib.request

BASE = "http://127.0.0.1:8000"
RUN = str(int(time.time()))
TRIPLES = [
    ("T1", ["identity", "truncate_chars", "llmlingua2"]),
    ("T2", ["pruning", "rerank_then_llmlingua2", "rerank_then_summarization"]),
]
QS = [
    ("G01", "Como tramito el DNI en RENAPER?"),
    ("G07", "Cual es el horario de la oficina comercial de EMSA en Posadas?"),
]


def http(method: str, path: str, body: dict | None = None, timeout: float = 300.0):
    data = None
    headers = {"Accept": "application/json"}
    if body is not None:
        data = json.dumps(body, ensure_ascii=False).encode()
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(BASE + path, data=data, headers=headers, method=method)
    t0 = time.perf_counter()
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read().decode()
            code = resp.status
    except urllib.error.HTTPError as exc:
        raw = exc.read().decode(errors="replace")
        code = exc.code
    except Exception as exc:
        return int((time.perf_counter() - t0) * 1000), 0, {"error": str(exc)}
    parsed = json.loads(raw) if raw else {}
    return int((time.perf_counter() - t0) * 1000), code, parsed


def main() -> int:
    print("run", RUN)
    for qid, prompt in QS:
        for slot, techs in TRIPLES:
            msg = f"{prompt} [bc-{RUN}-{qid}-{slot}]"
            opt, code, body = http(
                "POST",
                "/v1/compare",
                {"message": msg, "history": [], "techniques": techs},
            )
            cid = body.get("conversation_id")
            arms: list = []
            if code == 200 and cid is not None:
                _, _, ch = http(
                    "POST",
                    "/v1/compare/choice",
                    {"conversation_id": cid, "choice": "A"},
                    timeout=30,
                )
                arms = ch.get("arms") or []
            ret = max((int(a.get("retrieve_ms") or 0) for a in arms), default=-1)
            llm = max((int(a.get("llm_ms") or 0) for a in arms), default=-1)
            red = max((int(a.get("reduce_ms") or 0) for a in arms), default=-1)
            detail = " | ".join(
                f"{a.get('technique_id')}:red={a.get('reduce_ms')} llm={a.get('llm_ms')}"
                for a in arms
            )
            print(
                f"{qid} {slot} options={opt/1000:.2f}s retrieve={ret} "
                f"reduce_max={red} llm_max={llm} n={len(arms)} {detail}"
            )
            if code != 200:
                print("  error", body.get("error") or body.get("detail") or code)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
