"""LLMLingua-2 — clasificador token-level extractivo (pan2024llmlingua2).

Proceso teórico del paper (Findings ACL 2024) — compresión dura extractiva:
  1. Entrada: texto de chunks (+ query opcional; el paper es task-agnostic).
  2. Un encoder chico (BERT / XLM-R destilado) decide keep/drop por token.
  3. Se concatenan los tokens conservados hasta `target_tokens` (default 400).
  4. Salida: texto extractivo (palabras del original) → chunk `compressed`.

Backends:
  - `library` — PromptCompressor(use_llmlingua2=True) vía adapter. Paper-faithful.
  - `offline` — proxy léxico determinista (NO es Pan 2024). Para CI / sin pesos.
  - `auto`   — library si `llmlingua` está instalado; si no, offline (default tesis).

LongLLMLingua reusa este motor en el paso fine: no cambiar la firma de
`apply` ni de `drop_tokens_to_budget`.
"""

from __future__ import annotations

import importlib.util
import os
from typing import Any

from prototipo.compression.contract import (
    BACKEND_LIBRARY,
    BACKEND_OFFLINE,
    FAMILY_PROMPT,
    UNIT_TOKEN,
    TechniqueInput,
    TechniqueOutput,
)
from prototipo.compression.offline.text import (
    STOPWORDS,
    count_tokens,
    token_spans,
    tramite_token_keep_score,
)
from prototipo.core.context import CandidateSet, Chunk
from prototipo.core.identity import ApproxTokenCounter

BACKEND_AUTO = "auto"


def _allow_model_download() -> bool:
    return os.environ.get("S5_ALLOW_MODEL_DOWNLOAD", "").strip().lower() in {
        "1",
        "true",
        "yes",
        "si",
        "sí",
    }


def _llmlingua2_weights_cached(model_name: str | None = None) -> bool:
    """True si el snapshot HF ya está en disco (sin pegarle a la red)."""
    try:
        from huggingface_hub import try_to_load_from_cache  # type: ignore
    except Exception:
        return False
    name = (model_name or "").strip() or (
        "microsoft/llmlingua-2-bert-base-multilingual-cased-meetingbank"
    )
    try:
        # config.json basta para saber que el repo está materializado.
        path = try_to_load_from_cache(repo_id=name, filename="config.json")
        return bool(path) and path != "___not_found___"
    except Exception:
        return False


def llmlingua_lib_available() -> bool:
    """True si el paquete `llmlingua` está importable (sin cargar pesos)."""
    try:
        return importlib.util.find_spec("llmlingua") is not None
    except (ValueError, ModuleNotFoundError):
        return False


def resolve_backend(requested: str, *, model_name: str | None = None) -> str:
    """Resuelve auto|library|offline.

    `auto` sin pesos en caché y sin `S5_ALLOW_MODEL_DOWNLOAD` → offline inmediato
    (Docker local no cuelga compare en HuggingFace). `library` explícito sigue
    intentando, con timeout/fallback en `apply`.
    """
    name = (requested or BACKEND_AUTO).strip().lower()
    if name == BACKEND_OFFLINE:
        return BACKEND_OFFLINE
    if name == BACKEND_LIBRARY:
        return BACKEND_LIBRARY if llmlingua_lib_available() else BACKEND_OFFLINE
    # auto (default)
    if not llmlingua_lib_available():
        return BACKEND_OFFLINE
    if _allow_model_download() or _llmlingua2_weights_cached(model_name):
        return BACKEND_LIBRARY
    return BACKEND_OFFLINE


def _as_bool(value: Any, default: bool = False) -> bool:
    if isinstance(value, bool):
        return value
    if value is None or value == "":
        return default
    return str(value).strip().lower() in {"1", "true", "yes", "si", "sí", "on"}


def _as_int_list(value: Any) -> list[int]:
    if value is None or value == "":
        return []
    if isinstance(value, str):
        parts = [p.strip() for p in value.replace(";", ",").split(",") if p.strip()]
        return [int(p) for p in parts]
    if isinstance(value, (list, tuple)):
        return [int(x) for x in value]
    return [int(value)]


def _word_keep_score(token: str, query_terms: set[str]) -> float:
    """Heurística keep/drop offline. El paper usa un clasificador contextual."""
    if token in query_terms:
        return 1.0
    if token in STOPWORDS:
        return 0.05
    if token.isdigit():
        return 0.85
    return 0.4


def _surface(text: str, spans: list[tuple[str, int, int]], indices: list[int]) -> str:
    """Reconstruye en orden original; el score usa fold, la salida no parafrasea."""
    return " ".join(text[spans[i][1] : spans[i][2]] for i in indices)


def drop_tokens_to_budget(
    text: str,
    query: str,
    target_tokens: int,
    keep_score=None,
) -> str:
    """Poda extractiva hasta `target_tokens` (offline ≈ ranking léxico).

    Empaca los spans de mayor keep-score; si un token excede el tope se descarta
    y se sigue. Si ninguno entra, se conserva el primero (nunca string vacío).
    Con query vacío (task-agnostic offline) no hay boost de términos de pregunta.
    """
    score_fn = keep_score or _word_keep_score
    target_tokens = max(1, int(target_tokens))
    if count_tokens(text) <= target_tokens:
        return text
    query_terms = {tok for tok, _, _ in token_spans(query)} if query else set()
    spans = token_spans(text)
    if not spans:
        return text[: max(1, target_tokens * 4)]
    ranked_indices = sorted(
        range(len(spans)),
        key=lambda i: (-score_fn(spans[i][0], query_terms), i),
    )
    selected: set[int] = set()
    for index in ranked_indices:
        selected.add(index)
        preview = _surface(text, spans, sorted(selected))
        if count_tokens(preview) > target_tokens:
            selected.discard(index)
            if selected:
                continue
            selected.add(index)
            break
    kept_sorted = sorted(selected)
    if not kept_sorted:
        return text[spans[0][1] : spans[0][2]]
    return _surface(text, spans, kept_sorted)


class LLMLingua2Engine:
    """pan2024llmlingua2: extractivo token-level. Offline = proxy; library = paper."""

    method_id = "llmlingua2"
    family = FAMILY_PROMPT
    unit = UNIT_TOKEN
    extractive = True

    def apply(self, inp: TechniqueInput) -> TechniqueOutput:
        requested = inp.param_str("backend", BACKEND_AUTO).lower()
        model_name = inp.param_str("model_name", "") or None
        backend = resolve_backend(requested, model_name=model_name)
        if backend == BACKEND_LIBRARY:
            from concurrent.futures import ThreadPoolExecutor
            from concurrent.futures import TimeoutError as FuturesTimeout

            # Defensa extra: si igual intenta library y HF cuelga, cortar a los 12s.
            with ThreadPoolExecutor(max_workers=1) as pool:
                fut = pool.submit(self._library, inp, requested_backend=requested)
                try:
                    return fut.result(timeout=12)
                except FuturesTimeout as exc:
                    err: Exception = TimeoutError(
                        "llmlingua2 library timeout 12s (HF/PromptCompressor)"
                    )
                    err.__cause__ = exc
                except Exception as exc:  # noqa: BLE001
                    err = exc
            # #region agent log
            try:
                import json
                import pathlib
                import time

                payload = {
                    "sessionId": "0cd35a",
                    "runId": "post-fix",
                    "hypothesisId": "F",
                    "location": "llmlingua2/engine.py:apply",
                    "message": "library_fallback_offline",
                    "data": {
                        "method_id": inp.method_id,
                        "exc": type(err).__name__,
                        "msg": str(err)[:200],
                    },
                    "timestamp": int(time.time() * 1000),
                }
                with pathlib.Path("/app/prototipo/debug-0cd35a.log").open(
                    "a", encoding="utf-8"
                ) as fh:
                    fh.write(json.dumps(payload, ensure_ascii=False) + "\n")
            except Exception:
                pass
            # #endregion
            offline = self._offline(inp, requested_backend=requested)
            offline.warnings = list(offline.warnings or [])
            offline.warnings.append(
                f"{inp.method_id}: library falló ({type(err).__name__}); "
                "fallback offline (sin PromptCompressor / sin descarga HF)."
            )
            offline.extras = {
                **(offline.extras or {}),
                "library_fallback": True,
                "library_error": f"{type(err).__name__}: {err}"[:240],
            }
            return offline
        if requested in {BACKEND_AUTO, BACKEND_LIBRARY} and backend == BACKEND_OFFLINE:
            out = self._offline(inp, requested_backend=requested)
            out.warnings = list(out.warnings or [])
            out.warnings.append(
                f"{inp.method_id}: sin pesos HF en caché y S5_ALLOW_MODEL_DOWNLOAD "
                "off → offline inmediato (evita colgar compare)."
            )
            out.extras = {**(out.extras or {}), "library_fallback": True}
            # #region agent log
            try:
                import json
                import pathlib
                import time

                payload = {
                    "sessionId": "0cd35a",
                    "runId": "post-fix",
                    "hypothesisId": "F",
                    "location": "llmlingua2/engine.py:apply",
                    "message": "skip_library_no_cache",
                    "data": {"method_id": inp.method_id, "requested": requested},
                    "timestamp": int(time.time() * 1000),
                }
                with pathlib.Path("/app/prototipo/debug-0cd35a.log").open(
                    "a", encoding="utf-8"
                ) as fh:
                    fh.write(json.dumps(payload, ensure_ascii=False) + "\n")
            except Exception:
                pass
            # #endregion
            return out
        return self._offline(inp, requested_backend=requested)

    def _offline(self, inp: TechniqueInput, *, requested_backend: str) -> TechniqueOutput:
        target = max(1, inp.param_int("target_tokens", 400))
        origin = inp.origin_text
        # Offline proxy: por defecto sigue siendo query-aware (CI estable).
        # task_agnostic=true acerca el proxy al paper (sin boost de query).
        task_agnostic = _as_bool(inp.params.get("task_agnostic"), default=False)
        use_tramite = (
            inp.param_str("scorer", "overlap").strip().lower() == "tramite"
            or _as_bool(inp.params.get("protect_facts"), default=False)
        )
        keep_score = tramite_token_keep_score if use_tramite else _word_keep_score
        query_for_score = "" if task_agnostic else inp.query_text

        # Paso offline 1–4: tokenizar → rankear keep → empacar → chunk único.
        compressed = drop_tokens_to_budget(origin, query_for_score, target, keep_score)
        chunks = [
            Chunk(
                id="compressed",
                text=compressed,
                score=1.0,
                metadata={
                    "source_ids": [c.id for c in inp.chunks],
                    "backend": BACKEND_OFFLINE,
                    "method": inp.method_id,
                },
            )
        ]
        warn = (
            f"{inp.method_id}: backend=offline (proxy léxico, sin PromptCompressor); "
            f"target_tokens={target}. GAP vs Pan 2024 — usar backend=library|auto."
        )
        if requested_backend == BACKEND_AUTO:
            warn += " (auto→offline: llmlingua no instalado)"
        out = TechniqueOutput(
            chunks=chunks,
            warnings=[warn],
            extras={
                "tokens_in": count_tokens(origin),
                "target_tokens": target,
                "backend": BACKEND_OFFLINE,
                "backend_requested": requested_backend,
                "task_agnostic": task_agnostic,
                "scorer": "tramite_token" if use_tramite else "lexical_token",
            },
        )
        return out.stamped(
            family=self.family,
            unit=self.unit,
            extractive=True,
            method_id=inp.method_id,
            backend=BACKEND_OFFLINE,
        )

    def _library(self, inp: TechniqueInput, *, requested_backend: str) -> TechniqueOutput:
        from prototipo.adapters.llmlingua.reducer import (
            DEFAULT_LLMLINGUA2_MODEL,
            LLMLingua2Reducer,
        )

        target = max(1, int(inp.params.get("target_tokens") or 400))
        force_context_ids = _as_int_list(inp.params.get("force_context_ids"))
        use_context_level = _as_bool(
            inp.params.get("use_context_level_filter"), default=False
        )
        model_name = inp.param_str("model_name", DEFAULT_LLMLINGUA2_MODEL)
        # Paper: task-agnostic. El adapter ignora la pregunta aunque venga.
        task_agnostic = _as_bool(inp.params.get("task_agnostic"), default=True)

        reducer = LLMLingua2Reducer(
            target_tokens=target,
            model_name=model_name,
            force_context_ids=force_context_ids,
            use_context_level_filter=use_context_level,
            force_reserve_digit=_as_bool(
                inp.params.get("force_reserve_digit"), default=True
            ),
        )
        reduced = reducer.reduce(
            CandidateSet(chunks=list(inp.chunks)),
            inp.query,
            target,
            ApproxTokenCounter(),
        )
        text = reduced.text or ""
        chunks = [
            Chunk(
                id="compressed",
                text=text,
                metadata={
                    "backend": BACKEND_LIBRARY,
                    "source_ids": [c.id for c in inp.chunks],
                    "use_llmlingua2": True,
                    "task_agnostic": task_agnostic,
                    "force_context_ids": force_context_ids,
                },
            )
        ]
        warnings = list(reduced.warnings or [])
        if requested_backend == BACKEND_AUTO:
            warnings.append(
                f"{inp.method_id}: auto→library (llmlingua instalado); "
                "PromptCompressor(use_llmlingua2=True)"
            )
        out = TechniqueOutput(
            chunks=chunks,
            warnings=warnings,
            extras={
                "tokens_in": int(reduced.tokens_in or count_tokens(inp.origin_text)),
                "tokens_out": int(reduced.tokens_out or count_tokens(text)),
                "target_tokens": target,
                "backend": BACKEND_LIBRARY,
                "backend_requested": requested_backend,
                "task_agnostic": task_agnostic,
                "force_context_ids": force_context_ids,
                "model_name": model_name,
                "use_llmlingua2": True,
                "latency_ms": reduced.latency_ms,
            },
        )
        return out.stamped(
            family=self.family,
            unit=self.unit,
            extractive=True,
            method_id=inp.method_id,
            backend=BACKEND_LIBRARY,
        )
