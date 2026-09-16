#!/usr/bin/env python3
"""Crea testers demo recorriendo el flujo real: identify → ficha → compare → elección → Likert.

No inventa respuestas: cada turno llama POST /v1/compare en el API vivo y elige
entre A/B/C generados. Uso en el VPS (stack arriba):

  python3 prototipo/deploy/scripts/seed_demo_participants.py --base http://127.0.0.1:8000

Ingreso en la UI: correo + DNI (no hay contraseña de participante).
"""

from __future__ import annotations

import argparse
import json
import sys
import time
import urllib.error
import urllib.request
from itertools import combinations
from typing import Any

USERS = [
    {
        "email": "prueba10@elmisio.lab",
        "dni": "40111010",
        "first_name": "Lucia",
        "last_name": "Diez",
        "n": 10,
    },
    {
        "email": "prueba20@elmisio.lab",
        "dni": "40111020",
        "first_name": "Martin",
        "last_name": "Veinte",
        "n": 20,
    },
    {
        "email": "prueba30@elmisio.lab",
        "dni": "40111030",
        "first_name": "Sofia",
        "last_name": "Treinta",
        "n": 30,
    },
]

CANONICAL = [
    "identity",
    "truncate_chars",
    "llmlingua2",
    "pruning",
    "rerank_then_llmlingua2",
    "rerank_then_summarization",
]


def _hash_seed(seed: str) -> int:
    h = 2166136261
    for ch in seed:
        h ^= ord(ch)
        h = (h * 16777619) & 0xFFFFFFFF
    return h


def _shuffle(items: list[str], seed: str) -> list[str]:
    copy = list(items)
    h = _hash_seed(seed)
    for i in range(len(copy) - 1, 0, -1):
        h = (h * 1664525 + 1013904223) & 0xFFFFFFFF
        j = h % (i + 1)
        copy[i], copy[j] = copy[j], copy[i]
    return copy


def techniques_for_turn(assigned: list[str], turn: int, seed: str) -> list[str]:
    try:
        from prototipo.lab.seed import campaign_methods_for_turn

        return campaign_methods_for_turn(assigned, turn, seed)
    except Exception:
        pool = assigned if set(CANONICAL) <= set(assigned) else list(CANONICAL)
        unique: list[str] = []
        for item in pool:
            if item and item not in unique:
                unique.append(item)
        if len(unique) <= 3:
            triple = unique
        else:
            combos = list(combinations(unique, 3))
            triple = list(combos[(_hash_seed(seed) + max(0, turn)) % len(combos)])
        return _shuffle(triple, f"{seed or 'elm'}-{turn}")


def http(
    method: str,
    url: str,
    body: dict | None = None,
    timeout: int = 300,
) -> tuple[int, Any]:
    data = None
    headers = {"Accept": "application/json"}
    if body is not None:
        data = json.dumps(body).encode("utf-8")
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8")
            code = resp.status
    except urllib.error.HTTPError as exc:
        raw = exc.read().decode("utf-8", errors="replace")
        code = exc.code
    except Exception as exc:
        return 0, {"error": str(exc)}
    try:
        parsed: Any = json.loads(raw) if raw else {}
    except json.JSONDecodeError:
        parsed = raw
    return code, parsed


def person_of(bundle: dict) -> dict:
    state = bundle.get("state") or {}
    pid = str(state.get("current_id") or "")
    people = state.get("participants") or []
    for row in people:
        if str(row.get("id") or "") == pid:
            return row
    if isinstance(bundle.get("participant"), dict):
        return bundle["participant"]
    return people[-1] if people else {}


def pick_choice(answers: list[dict]) -> tuple[str, str]:
    best_label = "A"
    best_text = ""
    best_score = -1
    for item in answers:
        text = str(item.get("answer") or "").strip()
        label = str(item.get("label") or "A")
        score = len(text)
        if "http" in text.lower() or "turno" in text.lower() or "requisito" in text.lower():
            score += 80
        if score > best_score:
            best_score = score
            best_label = label
            best_text = text
    return best_label, best_text


def likert_of(text: str) -> dict[str, int]:
    n = len((text or "").strip())
    if n >= 420:
        u, c = 5, 4
    elif n >= 180:
        u, c = 4, 4
    else:
        u, c = 3, 3
    overall = round((u + c) / 2)
    return {
        "utilidad": u,
        "completitud": c,
        "claridad": u,
        "confianza": overall,
        "overall": overall,
    }


def gold_prompts(bundle: dict, person: dict) -> list[str]:
    state = bundle.get("state") or {}
    gold = {str(row.get("id")): str(row.get("prompt") or "") for row in (state.get("gold") or [])}
    assigned = person.get("assigned") or {}
    ids = assigned.get("gold_query_ids") or []
    out = [gold[gid] for gid in ids if gold.get(gid)]
    return [p for p in out if p.strip()]


def extra_prompts(base: str, used: set[str]) -> list[str]:
    code, cat = http("GET", f"{base}/v1/prompts", timeout=30)
    if code != 200 or not isinstance(cat, dict):
        return []
    out: list[str] = []
    for row in cat.get("questions") or []:
        prompt = str(row.get("prompt") or row.get("question") or "").strip()
        if prompt and prompt not in used:
            out.append(prompt)
            used.add(prompt)
    return out


def wait_health(base: str) -> None:
    for _ in range(40):
        code, body = http("GET", f"{base}/v1/health", timeout=20)
        if code == 200 and isinstance(body, dict) and body.get("ok"):
            print(f"health ok db={body.get('db_ok')} redis={body.get('redis_ok')} llm={body.get('llm')}")
            return
        time.sleep(3)
    raise SystemExit("FAIL: API no healthy")


def run_user(base: str, spec: dict[str, Any]) -> dict[str, Any]:
    n = int(spec["n"])
    code, ident = http(
        "POST",
        f"{base}/v1/lab/identify",
        {
            "email": spec["email"],
            "dni": spec["dni"],
            "first_name": spec["first_name"],
            "last_name": spec["last_name"],
            "create": True,
        },
        timeout=30,
    )
    if code >= 400 or not isinstance(ident, dict):
        raise SystemExit(f"FAIL identify {spec['email']}: {code} {ident!r}")
    person = person_of(ident)
    pid = str(person.get("id") or "")
    if not pid:
        raise SystemExit(f"FAIL no participant_id para {spec['email']}: {json.dumps(ident)[:500]}")

    for path, body in (
        ("/v1/lab/consent", {"participant_id": pid}),
        (
            "/v1/lab/profile",
            {
                "participant_id": pid,
                "first_name": spec["first_name"],
                "last_name": spec["last_name"],
                "dni": spec["dni"],
                "role": "Estudiante",
                "age_range": "25-34",
                "device": "desktop",
                "scope": "Posadas",
                "tramite_experience": "Algunas veces",
                "chatbot_experience": "Habitual",
            },
        ),
        ("/v1/lab/assign", {"participant_id": pid}),
    ):
        c, resp = http("POST", f"{base}{path}", body, timeout=30)
        if c >= 400:
            raise SystemExit(f"FAIL {path} {spec['email']}: {c} {resp!r}")
        if isinstance(resp, dict):
            person = person_of(resp) or person
            ident = resp

    assigned = person.get("assigned") or {}
    methods = [str(m) for m in (assigned.get("method_ids") or []) if m]
    seed = str(assigned.get("seed") or pid)
    prompts = gold_prompts(ident if isinstance(ident, dict) else {}, person)
    used = set(prompts)
    extras = extra_prompts(base, used)
    queue = prompts + extras
    if len(queue) < n:
        raise SystemExit(f"FAIL pocas preguntas ({len(queue)}) para {n} turnos de {spec['email']}")

    done = 0
    conv = None
    history: list[dict[str, str]] = []
    for turn, question in enumerate(queue):
        if done >= n:
            break
        techs = techniques_for_turn(methods, turn, seed)
        payload = {
            "message": question,
            "techniques": techs,
            "history": history,
            "conversation_id": conv,
            "user_id": 1,
            "participant_id": pid,
        }
        c, cmp = http("POST", f"{base}/v1/compare", payload, timeout=300)
        if c != 200 or not isinstance(cmp, dict):
            print(f"  skip compare HTTP {c} q={question[:60]!r}")
            continue
        if cmp.get("mode") == "simple" or not cmp.get("needs_rating"):
            print(f"  skip simple q={question[:60]!r}")
            continue
        answers = cmp.get("answers") or []
        if not answers:
            print(f"  skip empty answers q={question[:60]!r}")
            continue
        conv = cmp.get("conversation_id")
        choice, text = pick_choice(answers)
        c2, chosen = http(
            "POST",
            f"{base}/v1/compare/choice",
            {"conversation_id": conv, "choice": choice, "participant_id": pid},
            timeout=60,
        )
        scores = likert_of(text)
        scores.update({"participant_id": pid, "query": question, "conversation_id": conv})
        c3, _ = http("POST", f"{base}/v1/lab/likert", scores, timeout=30)
        ok = c2 < 400 and c3 < 400
        if not ok:
            print(f"  FAIL choice={c2} likert={c3} q={question[:60]!r}")
            continue
        done += 1
        history.append({"role": "user", "content": question})
        history.append({"role": "assistant", "content": text})
        print(f"  {spec['email']} {done}/{n} choice={choice} likert={scores['utilidad']}/{scores['completitud']} q={question[:48]!r}")

    if done < n:
        raise SystemExit(f"FAIL {spec['email']}: solo {done}/{n} turnos reales")
    return {"email": spec["email"], "dni": spec["dni"], "participant_id": pid, "n": done, "name": f"{spec['first_name']} {spec['last_name']}"}


def main() -> int:
    parser = argparse.ArgumentParser(description="Seed testers demo con compare real")
    parser.add_argument("--base", default="http://127.0.0.1:8000")
    args = parser.parse_args()
    base = args.base.rstrip("/")
    wait_health(base)
    rows = []
    for spec in USERS:
        print(f"=== {spec['email']} ({spec['n']} respuestas) ===")
        rows.append(run_user(base, spec))
    print("=== TESTers listos (ingreso: correo + DNI) ===")
    print(json.dumps(rows, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
