"""Paquete de exportación trazable: CSV, JSON, .tex, manifiesto SHA-256."""

from __future__ import annotations

import hashlib
import json
from typing import Any, Optional

from prototipo.lab.seed import CODEBOOK
from prototipo.lab.stats import method_stats, totals, valid_traces

# Etiquetas alineadas con prototipo/web/src/app/method-label.ts
METHOD_LABELS: dict[str, str] = {
    "identity": "Sin reducción (control)",
    "truncate_chars": "Truncado",
    "rerank": "Reordenamiento",
    "pruning": "Poda de oraciones",
    "cpc": "Poda CPC",
    "exit": "EXIT",
    "recomp": "RECOMP extractivo",
    "summarization": "Resumen extractivo",
    "llmlingua2": "LLMLingua-2",
    "longllmlingua": "LongLLMLingua",
    "compact": "Compact",
    "rerank_then_truncate": "Rerank + truncado",
    "rerank_then_llmlingua2": "Rerank + LLMLingua-2",
    "rerank_then_pruning": "Rerank + poda",
    "rerank_then_summarization": "Rerank + resumen",
    "pruning_then_truncate": "Poda + truncado",
    "llmlingua2_then_truncate": "LLMLingua-2 + truncado",
    "summarization_then_truncate": "Resumen + truncado",
    "rerank3_then_truncate": "Rerank top-3 + truncado",
    "rerank_pruning_truncate": "Rerank + poda + truncado",
    "rerank_llmlingua2_truncate": "Rerank + LLMLingua-2 + truncado",
    "rerank_summarization_truncate": "Rerank + resumen + truncado",
    "pruning_then_llmlingua2": "Poda + LLMLingua-2",
    "rerank_then_pruning_mild": "Rerank + poda suave",
    "rerank_then_llmlingua2_tight": "Rerank + LLMLingua-2 apretado",
    "pruning_then_summarization": "Poda + resumen",
    "rerank3_llmlingua2_truncate": "Rerank top-3 + LLMLingua-2 + truncado",
}

_WINNER_GOALS: dict[str, str] = {
    "compressionPct": "max",
    "tokensReducedTo": "min",
    "tokensCut": "max",
    "reduceMs": "min",
    "llmMs": "min",
    "latencyMs": "min",
    "tokensIn": "min",
    "ragas": "max",
    "costClaudeUsd": "min",
    "costGroqUsd": "min",
}


def _csv_cell(value: Any) -> str:
    text = "" if value is None else str(value)
    if any(ch in text for ch in '",\n'):
        return '"' + text.replace('"', '""') + '"'
    return text


def _esc_tex(value: str) -> str:
    return value.replace("_", "\\_").replace("%", "\\%")


def method_label(method_id: Any) -> str:
    key = str(method_id or "").strip()
    if not key:
        return "Técnica no revelada"
    return METHOD_LABELS.get(key, key.replace("_", " "))


def _as_float(value: Any) -> Optional[float]:
    if value is None or value == "":
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    if number != number:  # NaN
        return None
    return number


def _fmt_ms(value: Any) -> str:
    number = _as_float(value)
    if number is None:
        return "—"
    if number >= 1000:
        return f"{number / 1000:.2f} s"
    return f"{int(round(number))} ms"


def _fmt_num(value: Any, digits: int = 0) -> str:
    number = _as_float(value)
    if number is None:
        return "—"
    if digits > 0:
        return f"{number:.{digits}f}"
    return str(int(round(number)))


def _fmt_usd(value: Any) -> str:
    number = _as_float(value)
    if number is None:
        return "—"
    return f"${number:.4f}"


def _fmt_ragas(value: Any) -> str:
    number = _as_float(value)
    if number is None:
        return "—"
    return f"{number:.2f}"


def _dash(value: Any) -> str:
    if value is None or value == "":
        return "—"
    return str(value)


def _person_display(person: dict[str, Any], fallback: Any) -> tuple[str, str]:
    name = " ".join(
        part
        for part in [(person.get("first_name") or "").strip(), (person.get("last_name") or "").strip()]
        if part
    )
    code = str(person.get("code") or fallback or "")
    return name or code or str(fallback or "—"), code


def _compare_label(row: dict[str, Any], index: int) -> str:
    raw = str(row.get("compare_label") or "").strip().upper()
    if raw in {"A", "B", "C"}:
        return raw
    choice = str(row.get("compare_choice") or "").strip().upper()
    if choice in {"A", "B", "C"} and (
        row.get("compare_winner_id") == row.get("method_id") or row.get("compare_choice")
    ):
        return choice
    return chr(65 + min(index, 25))


def _label_rank(row: dict[str, Any]) -> int:
    label = str(row.get("compare_label") or row.get("compare_choice") or "").strip().upper()
    return {"A": 0, "B": 1, "C": 2}.get(label, 9)


def _ragas_of(row: dict[str, Any]) -> dict[str, Any]:
    from prototipo.data.ragas_metrics import pick_ragas

    return pick_ragas(row) or {}


def _ragas_score(ragas: dict[str, Any], key: str) -> Optional[float]:
    if (ragas.get("status") or "") != "ready":
        return None
    return _as_float(ragas.get(key))


def _ragas_mean(ragas: dict[str, Any]) -> Optional[float]:
    parts = [
        _ragas_score(ragas, "faithfulness"),
        _ragas_score(ragas, "answer_relevancy"),
        _ragas_score(ragas, "context_precision"),
    ]
    nums = [value for value in parts if value is not None]
    if not nums:
        return None
    return sum(nums) / len(nums)


def _ragas_status_es(ragas: dict[str, Any]) -> str:
    status = str(ragas.get("status") or "").strip()
    return {
        "ready": "listo",
        "pending": "pendiente",
        "skipped": "omitido",
        "error": "error",
    }.get(status, "sin evaluar" if not status else status)


def _compression_pct(row: dict[str, Any]) -> Optional[float]:
    pre = _as_float(row.get("tokens_received"))
    post = _as_float(row.get("tokens_reduced_to"))
    if pre is not None and pre > 0 and post is not None:
        return (1.0 - post / pre) * 100.0
    ratio = _as_float(row.get("compression_ratio"))
    if ratio is not None:
        return (1.0 - ratio) * 100.0
    return None


def _recorte_line(row: dict[str, Any]) -> str:
    ratio = _as_float(row.get("compression_ratio"))
    if ratio is not None:
        kept = int(round(ratio * 100))
        cut = max(0, 100 - kept)
        return f"quedó {kept}% · recorte {cut}%"
    pre = _as_float(row.get("tokens_received"))
    cut = _as_float(row.get("tokens_cut"))
    if pre and pre > 0 and cut is not None:
        return f"recorte {int(round((cut / pre) * 100))}%"
    pct = _compression_pct(row)
    if pct is None:
        return "—"
    return f"recorte {int(round(pct))}%"


def _human_line(likert: Any) -> str:
    if not isinstance(likert, dict) or not likert:
        return "Sin valoración Likert"
    bits: list[str] = []
    if likert.get("utilidad") is not None:
        bits.append(f"Útil {likert['utilidad']}/5")
    if likert.get("completitud") is not None:
        bits.append(f"Completa {likert['completitud']}/5")
    if likert.get("claridad") is not None:
        bits.append(f"Claridad {likert['claridad']}/5")
    if likert.get("confianza") is not None:
        bits.append(f"Confianza {likert['confianza']}/5")
    overall = likert.get("overall")
    if overall is not None and overall not in {likert.get("utilidad"), likert.get("completitud")}:
        bits.append(f"Overall {overall}/5")
    return " · ".join(bits) if bits else "Sin valoración Likert"


def _winner_flags(values: list[Optional[float]], goal: str, epsilon: float = 1e-9) -> list[bool]:
    flags = [False] * len(values)
    valid = [(i, v) for i, v in enumerate(values) if v is not None]
    if len(valid) < 2:
        return flags
    best = min(v for _, v in valid) if goal == "min" else max(v for _, v in valid)
    hits = [i for i, v in valid if abs(v - best) <= epsilon]
    if len(hits) == len(valid):
        return flags
    for index in hits:
        flags[index] = True
    return flags


def _arm_aspects(row: dict[str, Any]) -> dict[str, Optional[float]]:
    ragas = _ragas_of(row)
    llm_ms = _as_float(row.get("llm_ms"))
    if llm_ms is None:
        llm_ms = _as_float(row.get("latency_ms"))
    return {
        "compressionPct": _compression_pct(row),
        "tokensReducedTo": _as_float(row.get("tokens_reduced_to")),
        "tokensCut": _as_float(row.get("tokens_cut")),
        "reduceMs": _as_float(row.get("reduce_ms")),
        "llmMs": llm_ms,
        "latencyMs": _as_float(row.get("latency_ms")),
        "tokensIn": _as_float(row.get("tokens_in")),
        "ragas": _ragas_mean(ragas),
        "costClaudeUsd": _as_float(row.get("cost_claude_usd")),
        "costGroqUsd": _as_float(row.get("cost_groq_usd")),
    }


def _winners_for_rows(rows: list[dict[str, Any]]) -> list[dict[str, bool]]:
    empty = {key: False for key in _WINNER_GOALS}
    if len(rows) < 2:
        return [dict(empty) for _ in rows]
    aspects = [_arm_aspects(row) for row in rows]
    flags = [dict(empty) for _ in rows]
    for key, goal in _WINNER_GOALS.items():
        marked = _winner_flags([item.get(key) for item in aspects], goal)
        for index, yes in enumerate(marked):
            flags[index][key] = yes
    return flags


def _tag(yes: bool) -> str:
    return " mejor" if yes else ""


def _is_preferred(row: dict[str, Any], choice: str) -> bool:
    if choice and str(row.get("compare_choice") or "").strip().upper() == choice:
        return True
    winner = str(row.get("compare_winner_id") or "").strip()
    return bool(winner) and winner == str(row.get("method_id") or "")


def _group_key(row: dict[str, Any]) -> str:
    cid = row.get("conversation_id")
    pid = row.get("participant_id")
    if cid not in (None, ""):
        return f"{pid}::cid::{cid}"
    return f"{pid}::q::{row.get('query') or ''}"


def answer_turns(state: dict[str, Any]) -> list[dict[str, Any]]:
    """Agrupa trazas válidas en consultas A/B/C (una fila de traza = una respuesta generada)."""
    people = {p.get("id"): p for p in state.get("participants") or []}
    groups: dict[str, list[dict[str, Any]]] = {}
    order: list[str] = []
    for row in valid_traces(state):
        key = _group_key(row)
        if key not in groups:
            order.append(key)
            groups[key] = []
        groups[key].append(row)

    turns: list[dict[str, Any]] = []
    for index, key in enumerate(order, start=1):
        rows = sorted(groups[key], key=lambda row: (_label_rank(row), str(row.get("at") or ""), str(row.get("id") or "")))
        first = rows[0]
        person = people.get(first.get("participant_id")) or {}
        usuario, codigo = _person_display(person, first.get("participant_id"))
        preferred = next(
            (
                row
                for row in rows
                if row.get("compare_choice") or row.get("compare_winner_id") == row.get("method_id")
            ),
            None,
        )
        likert_row = next((row for row in rows if isinstance(row.get("likert"), dict)), preferred)
        likert = (likert_row or {}).get("likert") if isinstance((likert_row or {}).get("likert"), dict) else {}
        choice = ""
        if preferred:
            raw = str(preferred.get("compare_choice") or preferred.get("compare_label") or "").strip().upper()
            choice = raw if raw in {"A", "B", "C"} else _compare_label(preferred, rows.index(preferred))
        winners = _winners_for_rows(rows)
        arms = []
        for arm_i, row in enumerate(rows):
            label = _compare_label(row, arm_i)
            if choice and _is_preferred(row, choice):
                label = choice
            arms.append(
                {
                    "label": label,
                    "preferred": bool(choice) and (label == choice or _is_preferred(row, choice)),
                    "winners": winners[arm_i],
                    "row": row,
                }
            )
        turns.append(
            {
                "index": index,
                "usuario": usuario,
                "codigo": codigo,
                "email": person.get("email") or "",
                "dni": person.get("dni") or "",
                "participant_id": first.get("participant_id"),
                "query_id": first.get("query_id") or "",
                "query": first.get("query") or "",
                "at": first.get("at") or "",
                "choice": choice,
                "justification": str((preferred or {}).get("justification") or ""),
                "likert": likert,
                "conversation_id": first.get("conversation_id"),
                "arms": arms,
            }
        )
    return turns


def dataset_payload(state: dict[str, Any]) -> dict[str, Any]:
    protocol = state.get("protocol") or {}
    return {
        "schema": "tesis.lab.dataset.v1",
        "api_version": protocol.get("api_version") or "v1",
        "protocol": protocol,
        "gold": state.get("gold") or [],
        "participants": state.get("participants") or [],
        "traces": valid_traces(state),
        "compare_runs": (state.get("data_ledger") or {}).get("compare_runs") or [],
        "compare_choices": (state.get("data_ledger") or {}).get("compare_choices") or [],
        "client_quotas": (state.get("data_ledger") or {}).get("client_quotas") or {},
        "technique_ledger": (state.get("data_ledger") or {}).get("technique_ledger") or {},
        "query_index": (state.get("data_ledger") or {}).get("query_index") or {},
        "feedback": state.get("feedback") or [],
        "codebook": CODEBOOK,
    }


def dataset_json(state: dict[str, Any]) -> str:
    return json.dumps(dataset_payload(state), ensure_ascii=False, indent=2)


def sha256_hex(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def csv_traces(state: dict[str, Any]) -> str:
    headers = [
        "id",
        "session_id",
        "participant_id",
        "query_id",
        "query",
        "method_id",
        "eval_kind",
        "likert_overall",
        "likert_utilidad",
        "likert_claridad",
        "likert_completitud",
        "likert_confianza",
        "compare_choice",
        "compare_winner_id",
        "justification",
        "tokens_in",
        "tokens_out",
        "latency_ms",
        "retrieve_ms",
        "reduce_ms",
        "reduce_done_from_t0_ms",
        "llm_send_from_t0_ms",
        "llm_ms",
        "answer_from_t0_ms",
        "tokens_received",
        "tokens_reduced_to",
        "tokens_cut",
        "processing_speed_tok_s",
        "cost_claude_usd",
        "cost_groq_usd",
        "retrieved",
        "s4_fallback",
        "kb_fingerprint",
        "api_version",
        "at",
        "ragas_faithfulness",
        "ragas_answer_relevancy",
        "ragas_context_precision",
        "cr_pct",
        "t_comp_ms",
        "t_inf_ms",
        "t_total_ms",
        "host_cpu_pct",
        "host_ram_pct",
        "process_rss_mb",
        "ttft_ms",
        "llm_tok_s",
        "llm_retry_count",
        "llm_retry_backoff_ms",
        "cache_creation_input_tokens",
        "cache_read_input_tokens",
        "cost_claude_cache_usd",
        "redis_evicted_keys",
        "redis_keyspace_hits",
        "redis_keyspace_misses",
        "client_rtt_ms",
        "dwell_ms",
        "compare_inflight",
        "compare_inflight_max",
        "s4_score_max",
        "s4_score_mean",
        "s4_score_gap_12",
        "s4_n_categories",
        "s4_top_category",
        "human_faithfulness",
        "human_answer_relevancy",
        "human_context_precision",
    ]
    lines = [",".join(headers)]
    from prototipo.data.ops_metrics import pick_ops_flat
    from prototipo.data.ragas_metrics import pick_ragas
    from prototipo.data.s4_quality import flatten_s4_for_export

    for row in valid_traces(state):
        likert = row.get("likert") or {}
        metrics = row.get("metrics_json") if isinstance(row.get("metrics_json"), dict) else {}
        ragas = pick_ragas(row) or {}
        ops = pick_ops_flat(row)
        s4q = flatten_s4_for_export(
            metrics.get("s4_quality")
            if isinstance(metrics.get("s4_quality"), dict)
            else row.get("s4_quality") if isinstance(row.get("s4_quality"), dict) else {}
        )
        human = (
            metrics.get("human_ragas")
            if isinstance(metrics.get("human_ragas"), dict)
            else {}
        )
        t_comp = row.get("reduce_ms")
        if t_comp is None:
            t_comp = metrics.get("t_comp_ms") or metrics.get("reduce_ms")
        t_inf = row.get("llm_ms")
        if t_inf is None:
            t_inf = metrics.get("t_inf_ms") or metrics.get("llm_ms")
        t_total = row.get("latency_ms")
        if t_total is None and (t_comp is not None or t_inf is not None):
            t_total = int(t_comp or 0) + int(t_inf or 0)
        pre = row.get("tokens_received")
        if pre is None:
            pre = metrics.get("tokens_received") or metrics.get("tokens_pre")
        post = row.get("tokens_reduced_to")
        if post is None:
            post = metrics.get("tokens_reduced_to") or metrics.get("tokens_post")
        cr_pct = ""
        try:
            from prototipo.evaluation.research.formulas import compression_rate_pct

            computed = compression_rate_pct(pre, post)
            cr_pct = "" if computed is None else computed
        except Exception:
            try:
                if pre and float(pre) > 0 and post is not None:
                    cr_pct = round((1.0 - float(post) / float(pre)) * 100.0, 2)
            except (TypeError, ValueError):
                cr_pct = ""
        lines.append(
            ",".join(
                _csv_cell(v)
                for v in [
                    row.get("id"),
                    row.get("session_id"),
                    row.get("participant_id"),
                    row.get("query_id") or "",
                    row.get("query") or "",
                    row.get("method_id"),
                    row.get("eval_kind") or "",
                    likert.get("overall") if likert else "",
                    likert.get("utilidad") if likert else "",
                    likert.get("claridad") if likert else "",
                    likert.get("completitud") if likert else "",
                    likert.get("confianza") if likert else "",
                    row.get("compare_choice") or "",
                    row.get("compare_winner_id") or "",
                    row.get("justification") or "",
                    row.get("tokens_in") if row.get("tokens_in") is not None else "",
                    row.get("tokens_out") if row.get("tokens_out") is not None else "",
                    row.get("latency_ms"),
                    row.get("retrieve_ms") if row.get("retrieve_ms") is not None else "",
                    row.get("reduce_ms") if row.get("reduce_ms") is not None else "",
                    row.get("reduce_done_from_t0_ms") if row.get("reduce_done_from_t0_ms") is not None else "",
                    row.get("llm_send_from_t0_ms") if row.get("llm_send_from_t0_ms") is not None else "",
                    row.get("llm_ms") if row.get("llm_ms") is not None else "",
                    row.get("answer_from_t0_ms") if row.get("answer_from_t0_ms") is not None else "",
                    row.get("tokens_received") if row.get("tokens_received") is not None else "",
                    row.get("tokens_reduced_to") if row.get("tokens_reduced_to") is not None else "",
                    row.get("tokens_cut") if row.get("tokens_cut") is not None else "",
                    row.get("processing_speed_tok_s") if row.get("processing_speed_tok_s") is not None else "",
                    row.get("cost_claude_usd") if row.get("cost_claude_usd") is not None else "",
                    row.get("cost_groq_usd") if row.get("cost_groq_usd") is not None else "",
                    row.get("retrieved"),
                    row.get("s4_fallback"),
                    row.get("kb_fingerprint"),
                    row.get("api_version"),
                    row.get("at"),
                    ragas.get("faithfulness") if ragas.get("faithfulness") is not None else "",
                    ragas.get("answer_relevancy") if ragas.get("answer_relevancy") is not None else "",
                    ragas.get("context_precision") if ragas.get("context_precision") is not None else "",
                    cr_pct,
                    t_comp if t_comp is not None else "",
                    t_inf if t_inf is not None else "",
                    t_total if t_total is not None else "",
                    ops.get("host_cpu_pct", ""),
                    ops.get("host_ram_pct", ""),
                    ops.get("process_rss_mb", ""),
                    ops.get("ttft_ms", ""),
                    ops.get("llm_tok_s", ""),
                    ops.get("llm_retry_count", ""),
                    ops.get("llm_retry_backoff_ms", ""),
                    ops.get("cache_creation_input_tokens", ""),
                    ops.get("cache_read_input_tokens", ""),
                    ops.get("cost_claude_cache_usd", ""),
                    ops.get("redis_evicted_keys", ""),
                    ops.get("redis_keyspace_hits", ""),
                    ops.get("redis_keyspace_misses", ""),
                    ops.get("client_rtt_ms", ""),
                    ops.get("dwell_ms", ""),
                    ops.get("compare_inflight", ""),
                    ops.get("compare_inflight_max", ""),
                    s4q.get("s4_score_max", ""),
                    s4q.get("s4_score_mean", ""),
                    s4q.get("s4_score_gap_12", ""),
                    s4q.get("s4_n_categories", ""),
                    s4q.get("s4_top_category", ""),
                    human.get("human_faithfulness")
                    if human.get("human_faithfulness") is not None
                    else likert.get("human_faithfulness", ""),
                    human.get("human_answer_relevancy")
                    if human.get("human_answer_relevancy") is not None
                    else likert.get("human_answer_relevancy", ""),
                    human.get("human_context_precision")
                    if human.get("human_context_precision") is not None
                    else likert.get("human_context_precision", ""),
                ]
            )
        )
    return "\n".join(lines)


def csv_methods(state: dict[str, Any]) -> str:
    headers = [
        "method_id",
        "n_responses",
        "n_likert",
        "n_compare",
        "n_selections",
        "likert_mean",
        "likert_median",
        "likert_ci_low",
        "likert_ci_high",
        "likert_utilidad_mean",
        "likert_completitud_mean",
        "win_rate",
        "tokens_in_total",
        "tokens_out_total",
        "tokens_in_mean",
        "tokens_out_mean",
        "latency_ms_mean",
        "retrieve_ms_mean",
        "reduce_ms_mean",
        "llm_ms_mean",
        "answer_from_t0_ms_mean",
        "processing_speed_tok_s_mean",
        "tokens_received_mean",
        "tokens_reduced_to_mean",
        "tokens_cut_mean",
        "cost_claude_usd_mean",
        "cost_groq_usd_mean",
        "fallback_rate",
    ]
    lines = [",".join(headers)]
    for method in method_stats(state):
        values = [
            method["method_id"],
            method["n_responses"],
            method["n_likert"],
            method["n_compare"],
            method["n_selections"],
            method["likert_mean"] if method["likert_mean"] is not None else "",
            method["likert_median"] if method["likert_median"] is not None else "",
            method["likert_ci_low"] if method["likert_ci_low"] is not None else "",
            method["likert_ci_high"] if method["likert_ci_high"] is not None else "",
            method["likert_utilidad_mean"] if method["likert_utilidad_mean"] is not None else "",
            method["likert_completitud_mean"] if method["likert_completitud_mean"] is not None else "",
            method["win_rate"] if method["win_rate"] is not None else "",
            method["tokens_in_total"],
            method["tokens_out_total"],
            method["tokens_in_mean"] if method["tokens_in_mean"] is not None else "",
            method["tokens_out_mean"] if method["tokens_out_mean"] is not None else "",
            method["latency_mean"],
            method["retrieve_ms_mean"] if method.get("retrieve_ms_mean") is not None else "",
            method["reduce_ms_mean"] if method.get("reduce_ms_mean") is not None else "",
            method["llm_ms_mean"] if method.get("llm_ms_mean") is not None else "",
            method["answer_from_t0_ms_mean"] if method.get("answer_from_t0_ms_mean") is not None else "",
            method["processing_speed_tok_s_mean"] if method.get("processing_speed_tok_s_mean") is not None else "",
            method["tokens_received_mean"] if method.get("tokens_received_mean") is not None else "",
            method["tokens_reduced_to_mean"] if method.get("tokens_reduced_to_mean") is not None else "",
            method["tokens_cut_mean"] if method.get("tokens_cut_mean") is not None else "",
            method["cost_claude_usd_mean"] if method.get("cost_claude_usd_mean") is not None else "",
            method["cost_groq_usd_mean"] if method.get("cost_groq_usd_mean") is not None else "",
            method["fallback_rate"] if method["fallback_rate"] is not None else "",
        ]
        lines.append(",".join(_csv_cell(v) for v in values))
    return "\n".join(lines)


def codebook_csv() -> str:
    lines = ["variable,descripcion"]
    for item in CODEBOOK:
        lines.append(f"{item['key']},{_csv_cell(item['desc'])}")
    return "\n".join(lines)


def latex_table(state: dict[str, Any]) -> str:
    protocol = state.get("protocol") or {}
    t = totals(state)
    rows = []
    for method in method_stats(state):
        likert = "—" if method["likert_mean"] is None else f"{method['likert_mean']:.2f}"
        win = "—" if method["win_rate"] is None else f"{method['win_rate'] * 100:.0f}\\%"
        fallback = "—" if method["fallback_rate"] is None else f"{method['fallback_rate'] * 100:.0f}\\%"
        rows.append(
            " & ".join(
                [
                    _esc_tex(method["method_id"]),
                    str(method["n_responses"]),
                    str(method["n_selections"]),
                    likert,
                    win,
                    str(method["tokens_in_total"]),
                    str(method["tokens_out_total"]),
                    str(method["latency_mean"]),
                    fallback,
                ]
            )
            + " \\\\"
        )
    body = "\n".join(rows) if rows else "— & 0 & 0 & — & — & 0 & 0 & 0 & — \\\\"
    return "\n".join(
        [
            "\\begin{table}[ht]",
            "\\centering",
            "\\caption{Técnica vs Identity (C0): Likert, preferencia ciega, tokens y latencia.}",
            "\\label{tab:tecnicas}",
            "\\begin{tabular}{lrrrrrrrr}",
            "\\toprule",
            "Técnica & $n$ & Sel. & Likert & Win-rate & Tok.\\,in & Tok.\\,out & Lat.\\,(ms) & Fallback S4 \\\\",
            "\\midrule",
            body,
            "\\bottomrule",
            "\\end{tabular}",
            "\\smallskip",
            (
                "{\\small Protocolo "
                + _esc_tex(str(protocol.get("version") or ""))
                + "; KB "
                + _esc_tex(str(protocol.get("kb_fingerprint") or ""))
                + f"; n={t['n_responses']}; semilla "
                + _esc_tex(str(protocol.get("seed") or ""))
                + ".}"
            ),
            "\\end{table}",
        ]
    )


def rows_to_csv(headers: list[str], rows: list[list[Any]]) -> str:
    lines = [",".join(_csv_cell(h) for h in headers)]
    for row in rows:
        lines.append(",".join(_csv_cell(v) for v in row))
    return "\n".join(lines)


def csv_technique_results(state: dict[str, Any]) -> str:
    headers = [
        "tecnica",
        "respuestas",
        "selecciones",
        "winrate_pct",
        "likert_utilidad",
        "likert_completitud",
        "tokens_reducidos",
        "latencia_ms",
    ]
    lines = [",".join(headers)]
    for method in method_stats(state):
        win = method.get("win_rate")
        lines.append(
            ",".join(
                _csv_cell(v)
                for v in [
                    method["method_id"],
                    method["n_responses"],
                    method["n_selections"],
                    "" if win is None else round(float(win) * 100, 2),
                    method.get("likert_utilidad_mean") if method.get("likert_utilidad_mean") is not None else "",
                    method.get("likert_completitud_mean")
                    if method.get("likert_completitud_mean") is not None
                    else "",
                    method.get("tokens_cut_total") if method.get("tokens_cut_total") is not None else "",
                    method.get("latency_mean"),
                ]
            )
        )
    return "\n".join(lines)


def csv_users(state: dict[str, Any]) -> str:
    from prototipo.lab.stats import user_stats

    headers = [
        "codigo",
        "nombre",
        "correo",
        "dni",
        "estado",
        "rol",
        "cantidad_respondida",
        "selecciones",
        "tokens_utilizados",
    ]
    lines = [",".join(headers)]
    for user in user_stats(state):
        name = " ".join(
            part for part in [(user.get("first_name") or "").strip(), (user.get("last_name") or "").strip()] if part
        )
        tokens = int(user.get("tokens_in_total") or 0) + int(user.get("tokens_out_total") or 0)
        lines.append(
            ",".join(
                _csv_cell(v)
                for v in [
                    user.get("code"),
                    name,
                    user.get("email"),
                    user.get("dni"),
                    user.get("status"),
                    user.get("role"),
                    user.get("n_responses"),
                    user.get("n_selections"),
                    tokens,
                ]
            )
        )
    return "\n".join(lines)


def csv_logs(rows: list[dict[str, Any]]) -> str:
    headers = [
        "id",
        "at",
        "action",
        "entity",
        "entity_id",
        "participant_id",
        "actor",
        "actor_kind",
        "ip",
        "user_agent",
        "request_path",
        "request_method",
        "summary",
        "before",
        "after",
        "extra",
    ]
    lines = [",".join(headers)]
    for row in rows:
        lines.append(
            ",".join(
                _csv_cell(
                    json.dumps(row.get(key), ensure_ascii=False)
                    if key in {"before", "after", "extra"} and isinstance(row.get(key), (dict, list))
                    else row.get(key)
                )
                for key in headers
            )
        )
    return "\n".join(lines)


def _format_offered_answers(arms: list[dict[str, Any]]) -> str:
    parts: list[str] = []
    for arm in arms:
        row = arm["row"]
        mid = str(row.get("method_id") or "")
        label = arm.get("label") or "?"
        text = (row.get("answer") or "").strip()
        parts.append(f"{label} [{method_label(mid)} / {mid or '—'}]: {text}")
    return " | ".join(parts)


def _format_ragas_by_technique(arms: list[dict[str, Any]]) -> tuple[str, str, str, str]:
    faith_parts: list[str] = []
    relev_parts: list[str] = []
    prec_parts: list[str] = []
    status_parts: list[str] = []
    for arm in arms:
        row = arm["row"]
        mid = str(row.get("method_id") or "—")
        ragas = _ragas_of(row)
        faith = _ragas_score(ragas, "faithfulness")
        relev = _ragas_score(ragas, "answer_relevancy")
        prec = _ragas_score(ragas, "context_precision")
        faith_parts.append(f"{mid}:{'' if faith is None else faith}")
        relev_parts.append(f"{mid}:{'' if relev is None else relev}")
        prec_parts.append(f"{mid}:{'' if prec is None else prec}")
        status_parts.append(f"{mid}:{ragas.get('status') or ''}")
    return (
        " | ".join(faith_parts),
        " | ".join(relev_parts),
        " | ".join(prec_parts),
        " | ".join(status_parts),
    )


def csv_answers_pack(
    state: dict[str, Any],
    *,
    include_user: bool = False,
    include_metrics: bool = False,
    include_full: bool = False,
) -> str:
    """Una fila por pregunta/compare de todos los usuarios.

    - base: pregunta, respuestas ofrecidas por técnica, selección
    - include_user: identidad del participante
    - include_metrics: Likert de la pregunta + RAGAS por técnica y de la elegida
    - include_full: telemetría/costos de la elegida + ids + justificación
    """
    headers: list[str] = []
    if include_user:
        headers.extend(
            [
                "usuario",
                "codigo",
                "participant_id",
                "email",
                "dni",
                "estado",
            ]
        )
    headers.extend(
        [
            "query_id",
            "consulta",
            "fecha",
            "conversation_id",
            "respuestas_ofrecidas",
            "seleccion_opcion",
            "seleccion_tecnica",
            "seleccion_tecnica_id",
            "seleccion_respuesta",
        ]
    )
    if include_metrics:
        headers.extend(
            [
                "likert_utilidad",
                "likert_completitud",
                "likert_claridad",
                "likert_confianza",
                "likert_overall",
                "ragas_faithfulness_seleccion",
                "ragas_answer_relevancy_seleccion",
                "ragas_context_precision_seleccion",
                "ragas_status_seleccion",
                "ragas_faithfulness_por_tecnica",
                "ragas_answer_relevancy_por_tecnica",
                "ragas_context_precision_por_tecnica",
                "ragas_status_por_tecnica",
            ]
        )
    if include_full:
        headers.extend(
            [
                "justificacion",
                "tokens_in_seleccion",
                "tokens_out_seleccion",
                "tokens_received_seleccion",
                "tokens_reduced_to_seleccion",
                "tokens_cut_seleccion",
                "recorte_pct_seleccion",
                "latency_ms_seleccion",
                "retrieve_ms_seleccion",
                "reduce_ms_seleccion",
                "llm_ms_seleccion",
                "cost_claude_usd_seleccion",
                "cost_groq_usd_seleccion",
                "kb_fingerprint",
                "api_version",
                "eval_kind",
                "n_opciones",
            ]
        )

    lines = [",".join(headers)]
    people = {p.get("id"): p for p in state.get("participants") or []}
    for turn in answer_turns(state):
        arms = list(turn.get("arms") or [])
        preferred = next((arm for arm in arms if arm.get("preferred")), None)
        selected_row = (preferred or (arms[0] if arms else {})).get("row") or {}
        person = people.get(turn.get("participant_id")) or {}
        offered = _format_offered_answers(arms)
        values: list[Any] = []
        if include_user:
            values.extend(
                [
                    turn.get("usuario"),
                    turn.get("codigo"),
                    turn.get("participant_id"),
                    turn.get("email"),
                    turn.get("dni"),
                    person.get("status") or "",
                ]
            )
        values.extend(
            [
                turn.get("query_id"),
                turn.get("query"),
                turn.get("at"),
                turn.get("conversation_id"),
                offered,
                turn.get("choice") or "",
                method_label(selected_row.get("method_id")) if preferred else "",
                selected_row.get("method_id") if preferred else "",
                (selected_row.get("answer") or "").strip() if preferred else "",
            ]
        )
        if include_metrics:
            likert = turn.get("likert") if isinstance(turn.get("likert"), dict) else {}
            ragas_sel = _ragas_of(selected_row) if preferred else {}
            faith_all, relev_all, prec_all, status_all = _format_ragas_by_technique(arms)
            values.extend(
                [
                    likert.get("utilidad") if likert.get("utilidad") is not None else "",
                    likert.get("completitud") if likert.get("completitud") is not None else "",
                    likert.get("claridad") if likert.get("claridad") is not None else "",
                    likert.get("confianza") if likert.get("confianza") is not None else "",
                    likert.get("overall") if likert.get("overall") is not None else "",
                    _ragas_score(ragas_sel, "faithfulness")
                    if preferred and _ragas_score(ragas_sel, "faithfulness") is not None
                    else "",
                    _ragas_score(ragas_sel, "answer_relevancy")
                    if preferred and _ragas_score(ragas_sel, "answer_relevancy") is not None
                    else "",
                    _ragas_score(ragas_sel, "context_precision")
                    if preferred and _ragas_score(ragas_sel, "context_precision") is not None
                    else "",
                    (ragas_sel.get("status") or "") if preferred else "",
                    faith_all,
                    relev_all,
                    prec_all,
                    status_all,
                ]
            )
        if include_full:
            recorte = _compression_pct(selected_row) if preferred else None
            values.extend(
                [
                    turn.get("justification") or "",
                    selected_row.get("tokens_in") if preferred and selected_row.get("tokens_in") is not None else "",
                    selected_row.get("tokens_out") if preferred and selected_row.get("tokens_out") is not None else "",
                    selected_row.get("tokens_received")
                    if preferred and selected_row.get("tokens_received") is not None
                    else "",
                    selected_row.get("tokens_reduced_to")
                    if preferred and selected_row.get("tokens_reduced_to") is not None
                    else "",
                    selected_row.get("tokens_cut") if preferred and selected_row.get("tokens_cut") is not None else "",
                    "" if recorte is None else round(recorte, 2),
                    selected_row.get("latency_ms") if preferred and selected_row.get("latency_ms") is not None else "",
                    selected_row.get("retrieve_ms") if preferred and selected_row.get("retrieve_ms") is not None else "",
                    selected_row.get("reduce_ms") if preferred and selected_row.get("reduce_ms") is not None else "",
                    selected_row.get("llm_ms") if preferred and selected_row.get("llm_ms") is not None else "",
                    selected_row.get("cost_claude_usd")
                    if preferred and selected_row.get("cost_claude_usd") is not None
                    else "",
                    selected_row.get("cost_groq_usd")
                    if preferred and selected_row.get("cost_groq_usd") is not None
                    else "",
                    selected_row.get("kb_fingerprint") or "",
                    selected_row.get("api_version") or "",
                    selected_row.get("eval_kind") or "",
                    len(arms),
                ]
            )
        lines.append(",".join(_csv_cell(v) for v in values))
    return "\n".join(lines)


def csv_answers(state: dict[str, Any]) -> str:
    """Compat: respuestas con usuario + Likert/RAGAS (turno completo)."""
    return csv_answers_pack(state, include_user=True, include_metrics=True)


def csv_answers_metricas(state: dict[str, Any]) -> str:
    """Pregunta + ofrecidas + selección + Likert/RAGAS (sin PII)."""
    return csv_answers_pack(state, include_user=False, include_metrics=True)


def csv_answers_usuarios(state: dict[str, Any]) -> str:
    """Pregunta + ofrecidas + selección + usuario (sin métricas)."""
    return csv_answers_pack(state, include_user=True, include_metrics=False)


def csv_answers_metricas_usuario(state: dict[str, Any]) -> str:
    """Pregunta + ofrecidas + selección + usuario + Likert/RAGAS."""
    return csv_answers_pack(state, include_user=True, include_metrics=True)


def csv_answers_completo(state: dict[str, Any]) -> str:
    """Usuario + métricas + telemetría/costos de la selección + ids."""
    return csv_answers_pack(state, include_user=True, include_metrics=True, include_full=True)


def _format_arm_block(arm: dict[str, Any], likert: Any) -> str:
    row = arm["row"]
    winners = arm["winners"]
    ragas = _ragas_of(row)
    preferred = " Preferida" if arm.get("preferred") else ""
    context_best = winners.get("tokensCut") or winners.get("tokensReducedTo") or winners.get("compressionPct")
    cost_best = winners.get("costClaudeUsd") or winners.get("costGroqUsd")
    lines = [
        f"Opción {arm['label']}  {method_label(row.get('method_id'))}{preferred}",
        f"Pipeline: {row.get('method_id') or '—'}",
        "",
        (
            f"RAGAS Faithfulness {_fmt_ragas(_ragas_score(ragas, 'faithfulness'))}"
            f" · Relevancy {_fmt_ragas(_ragas_score(ragas, 'answer_relevancy'))}"
            f" · Precision {_fmt_ragas(_ragas_score(ragas, 'context_precision'))}"
            f" ({_ragas_status_es(ragas)}){_tag(winners.get('ragas'))}"
        ),
        (
            f"Tokens LLM in {_fmt_num(row.get('tokens_in'))}"
            f" · out {_fmt_num(row.get('tokens_out'))}{_tag(winners.get('tokensIn'))}"
        ),
        (
            f"Contexto recibidos {_fmt_num(row.get('tokens_received'))}"
            f" · reducidos a {_fmt_num(row.get('tokens_reduced_to'))}"
            f" · recortados {_fmt_num(row.get('tokens_cut'))}"
            f" · {_recorte_line(row)}{_tag(context_best)}"
        ),
        f"Latencia total {_fmt_ms(row.get('latency_ms'))}{_tag(winners.get('latencyMs'))}",
        (
            f"Tiempos T_retrieve {_fmt_ms(row.get('retrieve_ms'))}"
            f" · T_comp {_fmt_ms(row.get('reduce_ms'))}{_tag(winners.get('reduceMs'))}"
            f" · T_inf {_fmt_ms(row.get('llm_ms') if row.get('llm_ms') is not None else row.get('latency_ms'))}"
            f"{_tag(winners.get('llmMs'))}"
        ),
        (
            f"Hitos desde t0 reduce listo {_fmt_ms(row.get('reduce_done_from_t0_ms'))}"
            f" · envío LLM {_fmt_ms(row.get('llm_send_from_t0_ms'))}"
            f" · respuesta {_fmt_ms(row.get('answer_from_t0_ms') if row.get('answer_from_t0_ms') is not None else row.get('latency_ms'))}"
        ),
        (
            "Velocidad "
            + (
                f"{_fmt_num(row.get('processing_speed_tok_s'), 1)} tok/s (compresión)"
                if _as_float(row.get("processing_speed_tok_s")) is not None
                else "—"
            )
        ),
        (
            f"Costo est. Claude {_fmt_usd(row.get('cost_claude_usd'))}"
            f" · Groq {_fmt_usd(row.get('cost_groq_usd'))}{_tag(cost_best)}"
        ),
    ]
    if arm.get("preferred"):
        lines.append(f"Valoración humana {_human_line(likert)} (opción preferida)")
    extra = [
        f"Respuesta: {(row.get('answer') or '').strip() or '—'}",
        f"Trace ID: {_dash(row.get('id'))}",
        f"Query ID: {_dash(row.get('query_id'))}",
        f"Retrieved: {_dash(row.get('retrieved'))}",
        f"S4 fallback: {'sí' if row.get('s4_fallback') else 'no'}",
        f"KB fingerprint: {_dash(row.get('kb_fingerprint'))}",
        f"API version: {_dash(row.get('api_version'))}",
        f"Eval: {_dash(row.get('eval_kind'))}",
    ]
    judge = (_ragas_of(row) or {}).get("judge_model")
    if judge:
        extra.append(f"RAGAS juez: {judge}")
    lines.extend(["", *extra])
    return "\n".join(lines)


def text_answers_detail(state: dict[str, Any]) -> str:
    """Informe de todas las respuestas generadas, en el formato de la ficha A/B/C."""
    turns = answer_turns(state)
    n_arms = sum(len(turn["arms"]) for turn in turns)
    n_people = len({turn.get("participant_id") for turn in turns if turn.get("participant_id")})
    header = [
        "Detalle de respuestas generadas",
        f"Consultas: {len(turns)} · Respuestas: {n_arms} · Participantes: {n_people}",
        "",
    ]
    if not turns:
        header.append("No hay respuestas generadas para exportar.")
        return "\n".join(header).rstrip() + "\n"

    blocks = ["\n".join(header).rstrip(), ""]
    for turn in turns:
        chosen = turn.get("choice") or "—"
        meta = [
            f"======== Consulta {turn['index']} ========",
            f"Usuario: {turn['usuario']}",
            f"Código: {_dash(turn.get('codigo'))}",
            f"Participant ID: {_dash(turn.get('participant_id'))}",
            f"Correo: {_dash(turn.get('email'))}",
            f"DNI: {_dash(turn.get('dni'))}",
            f"Query ID: {_dash(turn.get('query_id'))}",
            f"Conversation ID: {_dash(turn.get('conversation_id'))}",
            f"Fecha: {_dash(turn.get('at'))}",
            f"Consulta: {turn.get('query') or '—'}",
            f"Elegida: opción {chosen}",
            f"Valoración humana: {_human_line(turn.get('likert'))}",
            f"Justificación: {turn.get('justification') or '—'}",
            "",
        ]
        arm_blocks = [_format_arm_block(arm, turn.get("likert")) for arm in turn["arms"]]
        blocks.append("\n".join(meta) + "\n\n".join(arm_blocks))
    return "\n\n".join(blocks).rstrip() + "\n"


def csv_answers_detail(state: dict[str, Any]) -> str:
    """Una fila por respuesta generada (brazo A/B/C) con todas las métricas de la ficha."""
    headers = [
        "n_consulta",
        "usuario",
        "codigo",
        "participant_id",
        "email",
        "dni",
        "query_id",
        "consulta",
        "fecha",
        "conversation_id",
        "opcion",
        "pipeline",
        "pipeline_id",
        "preferida",
        "elegida_consulta",
        "ragas_faithfulness",
        "ragas_answer_relevancy",
        "ragas_context_precision",
        "ragas_status",
        "ragas_judge_model",
        "tokens_in",
        "tokens_out",
        "tokens_received",
        "tokens_reduced_to",
        "tokens_cut",
        "recorte_pct",
        "latency_ms",
        "retrieve_ms",
        "reduce_ms",
        "llm_ms",
        "reduce_done_from_t0_ms",
        "llm_send_from_t0_ms",
        "answer_from_t0_ms",
        "processing_speed_tok_s",
        "cost_claude_usd",
        "cost_groq_usd",
        "likert_utilidad",
        "likert_completitud",
        "likert_claridad",
        "likert_confianza",
        "likert_overall",
        "justificacion",
        "retrieved",
        "s4_fallback",
        "kb_fingerprint",
        "api_version",
        "eval_kind",
        "trace_id",
        "respuesta",
        "mejor_ragas",
        "mejor_tokens_in",
        "mejor_contexto",
        "mejor_latencia",
        "mejor_t_comp",
        "mejor_t_inf",
        "mejor_costo",
    ]
    lines = [",".join(headers)]
    for turn in answer_turns(state):
        likert = turn.get("likert") if isinstance(turn.get("likert"), dict) else {}
        for arm in turn["arms"]:
            row = arm["row"]
            winners = arm["winners"]
            ragas = _ragas_of(row)
            recorte = _compression_pct(row)
            lines.append(
                ",".join(
                    _csv_cell(v)
                    for v in [
                        turn["index"],
                        turn.get("usuario"),
                        turn.get("codigo"),
                        turn.get("participant_id"),
                        turn.get("email"),
                        turn.get("dni"),
                        turn.get("query_id"),
                        turn.get("query"),
                        turn.get("at"),
                        turn.get("conversation_id"),
                        arm.get("label"),
                        method_label(row.get("method_id")),
                        row.get("method_id"),
                        "sí" if arm.get("preferred") else "no",
                        turn.get("choice") or "",
                        _ragas_score(ragas, "faithfulness")
                        if _ragas_score(ragas, "faithfulness") is not None
                        else "",
                        _ragas_score(ragas, "answer_relevancy")
                        if _ragas_score(ragas, "answer_relevancy") is not None
                        else "",
                        _ragas_score(ragas, "context_precision")
                        if _ragas_score(ragas, "context_precision") is not None
                        else "",
                        ragas.get("status") or "",
                        ragas.get("judge_model") or "",
                        row.get("tokens_in") if row.get("tokens_in") is not None else "",
                        row.get("tokens_out") if row.get("tokens_out") is not None else "",
                        row.get("tokens_received") if row.get("tokens_received") is not None else "",
                        row.get("tokens_reduced_to") if row.get("tokens_reduced_to") is not None else "",
                        row.get("tokens_cut") if row.get("tokens_cut") is not None else "",
                        "" if recorte is None else round(recorte, 2),
                        row.get("latency_ms") if row.get("latency_ms") is not None else "",
                        row.get("retrieve_ms") if row.get("retrieve_ms") is not None else "",
                        row.get("reduce_ms") if row.get("reduce_ms") is not None else "",
                        row.get("llm_ms") if row.get("llm_ms") is not None else "",
                        row.get("reduce_done_from_t0_ms")
                        if row.get("reduce_done_from_t0_ms") is not None
                        else "",
                        row.get("llm_send_from_t0_ms") if row.get("llm_send_from_t0_ms") is not None else "",
                        row.get("answer_from_t0_ms") if row.get("answer_from_t0_ms") is not None else "",
                        row.get("processing_speed_tok_s")
                        if row.get("processing_speed_tok_s") is not None
                        else "",
                        row.get("cost_claude_usd") if row.get("cost_claude_usd") is not None else "",
                        row.get("cost_groq_usd") if row.get("cost_groq_usd") is not None else "",
                        likert.get("utilidad") if likert.get("utilidad") is not None else "",
                        likert.get("completitud") if likert.get("completitud") is not None else "",
                        likert.get("claridad") if likert.get("claridad") is not None else "",
                        likert.get("confianza") if likert.get("confianza") is not None else "",
                        likert.get("overall") if likert.get("overall") is not None else "",
                        turn.get("justification") or "",
                        row.get("retrieved") if row.get("retrieved") is not None else "",
                        row.get("s4_fallback"),
                        row.get("kb_fingerprint") or "",
                        row.get("api_version") or "",
                        row.get("eval_kind") or "",
                        row.get("id") or "",
                        (row.get("answer") or "").strip(),
                        "sí" if winners.get("ragas") else "no",
                        "sí" if winners.get("tokensIn") else "no",
                        "sí"
                        if winners.get("tokensCut") or winners.get("tokensReducedTo") or winners.get("compressionPct")
                        else "no",
                        "sí" if winners.get("latencyMs") else "no",
                        "sí" if winners.get("reduceMs") else "no",
                        "sí" if winners.get("llmMs") else "no",
                        "sí" if winners.get("costClaudeUsd") or winners.get("costGroqUsd") else "no",
                    ]
                )
            )
    return "\n".join(lines)


def manifest(state: dict[str, Any], *, snapshot_id: str, sha256: str) -> dict[str, Any]:
    protocol = state.get("protocol") or {}
    people = state.get("participants") or []
    excluded = [p for p in people if p.get("status") == "excluded"]
    return {
        "snapshot_id": snapshot_id,
        "schema": "tesis.lab.manifest.v1",
        "sha256": sha256,
        "n_participants": totals(state)["n_complete"],
        "n_traces": totals(state)["n_responses"],
        "n_excluded": len(excluded),
        "exclusions": [
            {"id": p["id"], "code": p["code"], "reason": p.get("exclude_reason")}
            for p in excluded
        ],
        "seed": protocol.get("seed"),
        "protocol_version": protocol.get("version"),
        "kb_fingerprint": protocol.get("kb_fingerprint"),
        "api_version": protocol.get("api_version"),
    }
