"""Test masivo S5: 30 preguntas × políticas, métricas y ranking de 6.

Uso:
    py -3 -m prototipo.evaluation.campaign_s5.run_campaign
    py -3 -m prototipo.evaluation.campaign_s5.run_campaign --limit 5 --seed-only
"""

from __future__ import annotations

import argparse
import json
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

import yaml

from prototipo.compression.catalog import MethodCatalog
from prototipo.compression.decorator import TechniqueDecorator, build_decorator_chain, identity_chain
from prototipo.compression.offline.text import count_tokens, joined_text
from prototipo.compression.runner import run_compression_sequence
from prototipo.compression.sequence import list_named_sequences
from prototipo.compression.state import CompressionState, as_candidates, as_user_message
from prototipo.core.exceptions import KnowledgeBaseMissingError
from prototipo.evaluation.campaign_s5.metrics import (
    digit_recall,
    fact_recall,
    query_coverage,
    reduction,
    validity,
)
from prototipo.evaluation.technique_eval import (
    build_eval,
    conclusions_from_aggregates,
    estimate_llm_ms,
)

HERE = Path(__file__).resolve().parent
DEFAULT_QUESTIONS = HERE / "questions_30.yaml"
DEFAULT_POLICIES = HERE / "policies.yaml"
DEFAULT_OUT_DIR = HERE / "results"
S4_CACHE_NAME = "s4_cache.json"
CAMPAIGN_JSON = "campaign_latest.json"
S4_TIMEOUT_SEC = 8
_S4_DISABLED = False
PREVIEW_CHARS = 400
ANCHOR_IDS = ("identity", "truncate_chars")


def load_questions(path: Path | None = None) -> list[dict[str, Any]]:
    data = yaml.safe_load((path or DEFAULT_QUESTIONS).read_text(encoding="utf-8"))
    if isinstance(data, list):
        return list(data)
    return list((data or {}).get("questions") or (data or {}).get("items") or [])


def load_policies(path: Path | None = None) -> list[dict[str, Any]]:
    data = yaml.safe_load((path or DEFAULT_POLICIES).read_text(encoding="utf-8"))
    if isinstance(data, list):
        return list(data)
    return list((data or {}).get("policies") or [])


def _sequence_available(name: str) -> bool:
    return bool(name) and name in set(list_named_sequences())


def apply_policy(policy: dict[str, Any], question: str, candidates) -> Any:
    """Aplica technique (con params), sequence YAML o cadena inline."""
    catalog = MethodCatalog.from_file()
    kind = str(policy.get("kind") or "technique")
    method_id = str(policy.get("method_id") or policy.get("id") or "identity")
    params = dict(policy.get("params") or {})
    steps = list(policy.get("steps") or [])

    # Si hay steps explícitos (p. ej. scorer=tramite), no usar el YAML sin params.
    if steps:
        pairs = []
        for step in steps:
            technique = catalog.build(str(step["method"]))
            pairs.append((technique, dict(step.get("params") or {})))
        chain = build_decorator_chain(pairs)
        state = CompressionState(
            user_message=as_user_message(question),
            candidates=as_candidates(candidates),
            sequence_name=method_id,
        )
        return chain(state).to_reduced_context()

    if kind == "sequence" or _sequence_available(method_id):
        return run_compression_sequence(
            method_id, question, candidates, catalog=catalog
        )

    technique = catalog.build(method_id)
    chain = TechniqueDecorator(identity_chain, technique, params)
    state = CompressionState(
        user_message=as_user_message(question),
        candidates=as_candidates(candidates),
        sequence_name=method_id,
    )
    return chain(state).to_reduced_context()


def _chunks_to_dicts(chunks) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for i, item in enumerate(chunks or []):
        if isinstance(item, dict):
            out.append(
                {
                    "id": str(item.get("id", i)),
                    "text": str(item.get("text") or ""),
                    "score": float(item.get("score") or 0.0),
                    "metadata": dict(item.get("metadata") or {}),
                }
            )
            continue
        out.append(
            {
                "id": str(getattr(item, "id", i)),
                "text": str(getattr(item, "text", "") or ""),
                "score": float(getattr(item, "score", 0.0) or 0.0),
                "metadata": dict(getattr(item, "metadata", None) or {}),
            }
        )
    return out


def _seed_candidates(question: dict[str, Any]) -> list[dict[str, Any]]:
    return _chunks_to_dicts(question.get("seed_chunks") or [])


def _load_s4_cache(path: Path) -> dict[str, Any]:
    if not path.is_file():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}
    return data if isinstance(data, dict) else {}


def _save_s4_cache(path: Path, cache: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(cache, ensure_ascii=False, indent=2), encoding="utf-8")


def _call_s4(question_text: str) -> list[dict[str, Any]]:
    from prototipo.core.turn import elmisio_s4_manager

    manager = elmisio_s4_manager()
    result = manager.run_until_s4(
        {"question": question_text, "history": [{"role": "assistant", "content": "."}]}
    )
    return _chunks_to_dicts(result.candidates.chunks)


def retrieve_candidates(
    question: dict[str, Any],
    *,
    seed_only: bool,
    cache: dict[str, Any],
    cache_path: Path | None,
) -> tuple[list[dict[str, Any]], str]:
    qid = str(question.get("id") or "")
    text = str(question.get("question") or "")
    seed = _seed_candidates(question)
    if seed_only:
        return seed, "seed"

    cached = cache.get(qid) if qid else None
    if isinstance(cached, dict) and cached.get("chunks"):
        src = str(cached.get("source") or "s4")
        return _chunks_to_dicts(cached["chunks"]), src

    chunks: list[dict[str, Any]] = []
    global _S4_DISABLED
    if not _S4_DISABLED:
        try:
            with ThreadPoolExecutor(max_workers=1) as pool:
                future = pool.submit(_call_s4, text)
                chunks = future.result(timeout=S4_TIMEOUT_SEC)
        except (
            ImportError,
            KnowledgeBaseMissingError,
            TimeoutError,
            OSError,
            RuntimeError,
            FileNotFoundError,
            Exception,
        ):
            _S4_DISABLED = True
            chunks = []

    if chunks:
        if qid:
            cache[qid] = {"chunks": chunks, "source": "s4"}
            if cache_path is not None:
                _save_s4_cache(cache_path, cache)
        return chunks, "s4"

    try:
        from prototipo.evaluation.campaign_s5.kb_lexical import retrieve_kb_pages

        kb_chunks = retrieve_kb_pages(text)
    except Exception:
        kb_chunks = []
    if kb_chunks:
        if qid:
            cache[qid] = {"chunks": kb_chunks, "source": "kb"}
            if cache_path is not None:
                _save_s4_cache(cache_path, cache)
        return kb_chunks, "kb"
    return seed, "seed"


def _reduced_text(reduced) -> str:
    text = getattr(reduced, "text", None)
    if text:
        return str(text)
    chunks = getattr(reduced, "chunks", None) or []
    return joined_text(chunks)


def _mean(values: list[Optional[float]]) -> Optional[float]:
    nums = [float(v) for v in values if v is not None]
    if not nums:
        return None
    return sum(nums) / len(nums)


def _policy_score(mean_validity: float, mean_reduction: float, mean_fact: Optional[float]) -> float:
    score = 0.55 * mean_validity + 0.45 * mean_reduction
    if mean_fact is not None and mean_fact < 0.5:
        score *= 0.7
    return score


def _is_rerank_truncate(row: dict[str, Any]) -> bool:
    pid = row["id"]
    if pid == "rerank_pruning_truncate":
        return False
    return "rerank" in pid and "truncate" in pid


def _is_prompt(row: dict[str, Any]) -> bool:
    return row.get("family") == "prompt" or "llmlingua" in row["id"]


def _is_prune_exit(row: dict[str, Any]) -> bool:
    pid = row["id"]
    return (
        row.get("family") == "prune"
        or pid in {"exit", "pruning", "cpc", "rerank_then_exit", "rerank_then_pruning"}
        or "exit" in pid
        or pid.endswith("_pruning")
        or pid.endswith("then_pruning")
    )


def _is_summarize_or_rpt(row: dict[str, Any]) -> bool:
    pid = row["id"]
    return (
        row.get("family") == "summarize"
        or pid in {"recomp", "rerank_then_summarization", "rerank_pruning_truncate"}
        or "recomp" in pid
        or "summar" in pid
    )


def suggest_six(aggregates: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """identity + truncate_chars + 4 de familias distintas (score 0.55/0.45)."""
    by_id = {row["id"]: row for row in aggregates}

    def pack(pid: str, reason: str) -> dict[str, Any]:
        row = by_id[pid]
        return {
            "id": pid,
            "reason": reason,
            "validity": row["mean_validity"],
            "reduction": row["mean_reduction"],
            "fact_recall": row["mean_fact_recall"],
        }

    chosen: list[dict[str, Any]] = []
    used: set[str] = set()

    for pid, reason in (
        ("identity", "Ancla C0: contexto sin comprimir."),
        ("truncate_chars", "Ancla de producto: corte ciego a 1200 caracteres."),
    ):
        if pid in by_id:
            chosen.append(pack(pid, reason))
            used.add(pid)

    remaining = [row for row in aggregates if row["id"] not in used]
    remaining.sort(key=lambda row: (-float(row.get("score") or 0.0), row["id"]))

    slots = (
        ("combo rerank+truncate", _is_rerank_truncate),
        ("prompt/llmlingua", _is_prompt),
        ("prune/exit", _is_prune_exit),
        ("summarize/recomp o RPT", _is_summarize_or_rpt),
    )
    used_families = {by_id[pid]["family"] for pid in used if pid in by_id}

    for label, pred in slots:
        for row in remaining:
            if row["id"] in used or not pred(row):
                continue
            chosen.append(pack(row["id"], f"Mejor de {label} (score={row['score']:.3f})."))
            used.add(row["id"])
            used_families.add(row["family"])
            break

    prune_in_six = sum(1 for item in chosen if by_id.get(item["id"], {}).get("family") == "prune")
    for row in remaining:
        if len(chosen) >= 6:
            break
        if row["id"] in used:
            continue
        if row["family"] == "prune" and prune_in_six >= 1:
            continue
        if row["family"] in used_families:
            continue
        chosen.append(
            pack(row["id"], f"Diversidad de familia {row['family']} (score={row['score']:.3f}).")
        )
        used.add(row["id"])
        used_families.add(row["family"])
        if row["family"] == "prune":
            prune_in_six += 1

    for row in remaining:
        if len(chosen) >= 6:
            break
        if row["id"] in used:
            continue
        if row["family"] == "prune" and prune_in_six >= 2:
            continue
        chosen.append(pack(row["id"], f"Siguiente mejor score ({row['score']:.3f})."))
        used.add(row["id"])
        if row["family"] == "prune":
            prune_in_six += 1

    return chosen


def _aggregate(policies: list[dict[str, Any]], rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    by_policy: dict[str, list[dict[str, Any]]] = {}
    family_of = {str(p.get("id")): str(p.get("family") or "") for p in policies}
    for row in rows:
        by_policy.setdefault(row["policy"], []).append(row)
    aggregates: list[dict[str, Any]] = []
    for policy in policies:
        pid = str(policy.get("id"))
        items = by_policy.get(pid, [])
        mean_val = _mean([item.get("validity") for item in items]) or 0.0
        mean_red = _mean([item.get("reduction") for item in items]) or 0.0
        mean_fact = _mean([item.get("fact_recall") for item in items])
        mean_out = _mean([item.get("tokens_out") for item in items]) or 0.0
        mean_received = _mean([item.get("tokens_received") for item in items]) or 0.0
        mean_cut = _mean([item.get("tokens_cut") for item in items]) or 0.0
        aggregates.append(
            {
                "id": pid,
                "kind": policy.get("kind"),
                "family": family_of.get(pid, ""),
                "role": policy.get("role"),
                "n_items": len(items),
                "mean_validity": mean_val,
                "mean_reduction": mean_red,
                "mean_fact_recall": mean_fact,
                "mean_tokens_out": mean_out,
                "mean_tokens_received": mean_received,
                "mean_tokens_cut": mean_cut,
                "mean_query_coverage": _mean([item.get("query_coverage") for item in items]),
                "mean_digit_recall": _mean([item.get("digit_recall") for item in items]),
                "mean_reduce_ms": _mean([item.get("reduce_ms") for item in items]),
                "mean_retrieve_ms": _mean([item.get("retrieve_ms") for item in items]),
                "mean_reduce_done_from_t0_ms": _mean(
                    [item.get("reduce_done_from_t0_ms") for item in items]
                ),
                "mean_llm_send_from_t0_ms": _mean(
                    [item.get("llm_send_from_t0_ms") for item in items]
                ),
                "mean_llm_ms": _mean([item.get("llm_ms") for item in items]),
                "mean_answer_from_t0_ms": _mean([item.get("answer_from_t0_ms") for item in items]),
                "mean_processing_speed_tok_s": _mean(
                    [item.get("processing_speed_tok_s") for item in items]
                ),
                "mean_cost_claude_usd": _mean([item.get("cost_claude_usd") for item in items]),
                "mean_cost_groq_usd": _mean([item.get("cost_groq_usd") for item in items]),
                "mean_cost_saved_vs_identity_usd": _mean(
                    [item.get("cost_saved_vs_identity_usd") for item in items]
                ),
                "worth_compressing_share": _mean(
                    [1.0 if item.get("worth_compressing") else 0.0 for item in items]
                ),
                "score": _policy_score(mean_val, mean_red, mean_fact),
            }
        )
    return aggregates


def run(
    limit: int | None = None,
    seed_only: bool = False,
    out_dir: Path | None = None,
    questions_path: Path | None = None,
    policies_path: Path | None = None,
) -> dict[str, Any]:
    questions = load_questions(questions_path)
    policies = load_policies(policies_path)
    if limit is not None:
        questions = questions[: max(0, int(limit))]

    dest = Path(out_dir) if out_dir is not None else DEFAULT_OUT_DIR
    dest.mkdir(parents=True, exist_ok=True)
    cache_path = dest / S4_CACHE_NAME
    cache = {} if seed_only else _load_s4_cache(cache_path)

    per_item: list[dict[str, Any]] = []
    sources: list[str] = []
    candidates_by_q: dict[str, tuple[list[dict[str, Any]], str, int]] = {}

    for question in questions:
        qid = str(question.get("id") or "")
        t_ret = time.perf_counter()
        chunks, source = retrieve_candidates(
            question, seed_only=seed_only, cache=cache, cache_path=None if seed_only else cache_path
        )
        retrieve_ms = max(0, int((time.perf_counter() - t_ret) * 1000))
        candidates_by_q[qid] = (chunks, source, retrieve_ms)
        sources.append(source)

    unique_sources = set(sources)
    if len(unique_sources) == 1:
        retrieval_mode = next(iter(unique_sources))
    else:
        retrieval_mode = "mixed"

    for question in questions:
        qid = str(question.get("id") or "")
        qtext = str(question.get("question") or "")
        chunks, source, retrieve_ms = candidates_by_q[qid]
        original = "\n\n".join(c["text"] for c in chunks if c.get("text"))
        must_keep = [str(k) for k in (question.get("must_keep") or [])]
        tokens_in_origin = count_tokens(original)

        for policy in policies:
            pid = str(policy.get("id"))
            t_reduce = time.perf_counter()
            reduced = apply_policy(policy, qtext, chunks)
            reduce_ms = max(0, int((time.perf_counter() - t_reduce) * 1000))
            compressed = _reduced_text(reduced)
            tokens_in = int(getattr(reduced, "tokens_in", 0) or 0) or tokens_in_origin
            tokens_out = int(getattr(reduced, "tokens_out", 0) or 0) or count_tokens(compressed)
            ratio = float(getattr(reduced, "ratio", 0.0) or 0.0)
            if not ratio and tokens_in:
                ratio = tokens_out / tokens_in
            qcov = query_coverage(qtext, compressed)
            frecall = fact_recall(must_keep, original, compressed)
            drecall = digit_recall(original, compressed)
            val = validity(qcov, frecall)
            red = reduction(tokens_in, tokens_out)
            llm_ms = estimate_llm_ms(tokens_out)
            eval_row = build_eval(
                policy_id=pid,
                original=original,
                compressed=compressed,
                question=qtext,
                must_keep=must_keep,
                tokens_received=tokens_in,
                tokens_reduced_to=tokens_out,
                tokens_prompt=tokens_out,
                identity_tokens_prompt=tokens_in_origin,
                retrieve_ms=retrieve_ms,
                reduce_ms=reduce_ms,
                llm_ms=llm_ms,
                llm_called=False,
            )
            timings = eval_row.timings.as_dict()
            per_item.append(
                {
                    "question_id": qid,
                    "question": qtext,
                    "category": question.get("category"),
                    "policy": pid,
                    "tokens_in": tokens_in,
                    "tokens_out": tokens_out,
                    "tokens_received": eval_row.tokens_received,
                    "tokens_reduced_to": eval_row.tokens_reduced_to,
                    "tokens_cut": eval_row.tokens_cut,
                    "chars_received": eval_row.chars_received,
                    "chars_reduced_to": eval_row.chars_reduced_to,
                    "ratio": ratio,
                    "query_coverage": qcov,
                    "fact_recall": frecall,
                    "digit_recall": drecall,
                    "validity": val,
                    "reduction": red,
                    "retrieve_ms": timings["retrieve_ms"],
                    "reduce_ms": timings["reduce_ms"],
                    "reduce_done_from_t0_ms": timings["reduce_done_from_t0_ms"],
                    "llm_send_from_t0_ms": timings["llm_send_from_t0_ms"],
                    "llm_ms": timings["llm_ms"],
                    "answer_from_t0_ms": timings["answer_from_t0_ms"],
                    "llm_timed": False,
                    "llm_ms_source": "estimate",
                    "tokens_completion_est": eval_row.tokens_completion_est,
                    "processing_speed_tok_s": eval_row.processing_speed_tok_s,
                    "cost_claude_usd": eval_row.cost_claude_usd,
                    "cost_groq_usd": eval_row.cost_groq_usd,
                    "cost_identity_claude_usd": eval_row.cost_identity_claude_usd,
                    "cost_saved_vs_identity_usd": eval_row.cost_saved_vs_identity_usd,
                    "worth_compressing": eval_row.worth_it.get("worth_compressing"),
                    "worth_it": eval_row.worth_it,
                    "eval": eval_row.as_dict(),
                    "preview": compressed[:PREVIEW_CHARS],
                    "source": source,
                }
            )

    aggregates = _aggregate(policies, per_item)
    payload = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "n_questions": len(questions),
        "n_policies": len(policies),
        "retrieval_mode": retrieval_mode,
        "eval_schema": "tesis.technique_eval.v1",
        "per_policy": aggregates,
        "per_item": per_item,
        "suggested_six": suggest_six(aggregates),
        "conclusions": conclusions_from_aggregates(aggregates),
    }
    out_file = dest / CAMPAIGN_JSON
    out_file.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return payload


def main(argv: list[str] | None = None) -> dict[str, Any]:
    parser = argparse.ArgumentParser(description="Campaña S5 de previsión (30×políticas).")
    parser.add_argument("--limit", type=int, default=None, help="Máximo de preguntas (debug).")
    parser.add_argument("--seed-only", action="store_true", help="No llama a S4; usa seed_chunks.")
    parser.add_argument("--out-dir", type=Path, default=None, help="Carpeta de JSON de resultados.")
    args = parser.parse_args(argv)
    payload = run(limit=args.limit, seed_only=args.seed_only, out_dir=args.out_dir)
    six = ", ".join(item["id"] for item in payload.get("suggested_six") or [])
    print(
        f"{payload['n_questions']} preguntas x {payload['n_policies']} politicas "
        f"({payload['retrieval_mode']}) -> {CAMPAIGN_JSON}; suggested_six: {six}"
    )
    return payload


if __name__ == "__main__":
    main()
