"""Paquete de exportación trazable: CSV, JSON, .tex, manifiesto SHA-256."""

from __future__ import annotations

import hashlib
import json
from typing import Any

from prototipo.lab.seed import CODEBOOK
from prototipo.lab.stats import method_stats, totals, valid_traces


def _csv_cell(value: Any) -> str:
    text = "" if value is None else str(value)
    if any(ch in text for ch in '",\n'):
        return '"' + text.replace('"', '""') + '"'
    return text


def _esc_tex(value: str) -> str:
    return value.replace("_", "\\_").replace("%", "\\%")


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
    ]
    lines = [",".join(headers)]
    from prototipo.data.ragas_metrics import pick_ragas

    for row in valid_traces(state):
        likert = row.get("likert") or {}
        metrics = row.get("metrics_json") if isinstance(row.get("metrics_json"), dict) else {}
        ragas = pick_ragas(row) or {}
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
