"""LLMLingua-2 — clasificador token-level extractivo (pan2024llmlingua2).

Proceso técnico del paper (Findings ACL 2024):
  1. Un encoder destilado (BERT / XLM-R) mira cada token del prompt.
  2. Decide keep/drop (task-agnostic; ElMisio lo usa question-aware).
  3. Concatena los tokens que sobreviven hasta `target_tokens`.
  Lo que queda salió del PDF: no parafrasea.

Proceso técnico de `backend=offline` (proxy léxico, sin PromptCompressor):
  1. Tokenizar el concatenado en spans de superficie.
  2. Rankear keep: término de query > dígito > contenido > stopword.
  3. Empacar en orden original hasta el presupuesto.
  4. Devolver un único chunk `compressed`.

`backend=library` llama al adapter Microsoft. No se descarga en la suite.
LongLLMLingua reusa este motor en el paso fine: no cambiar la firma.
"""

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


def _word_keep_score(token: str, query_terms: set[str]) -> float:
    """Heurística keep/drop. El paper usa un clasificador contextual bidireccional."""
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


def _protect_facts(value) -> bool:
    if isinstance(value, bool):
        return value
    if value is None or value == "":
        return False
    return str(value).strip().lower() in {"1", "true", "yes", "si", "sí", "on"}


def drop_tokens_to_budget(text: str, query: str, target_tokens: int, keep_score=None) -> str:
    """Poda extractiva query-aware hasta `target_tokens` (offline ≈ ranking léxico).

    Empaca los spans de mayor keep-score; si un token excede el tope se descarta
    y se sigue. Si ninguno entra, se conserva el primero (nunca string vacío).
    """
    score_fn = keep_score or _word_keep_score
    target_tokens = max(1, int(target_tokens))
    if count_tokens(text) <= target_tokens:
        return text
    query_terms = {tok for tok, _, _ in token_spans(query)}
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
    """pan2024llmlingua2: extractivo token-level. Offline ≈ clasificador léxico."""

    method_id = "llmlingua2"
    family = FAMILY_PROMPT
    unit = UNIT_TOKEN
    extractive = True

    def apply(self, inp: TechniqueInput) -> TechniqueOutput:
        backend = inp.param_str("backend", BACKEND_OFFLINE).lower()
        if backend == BACKEND_LIBRARY:
            return self._library(inp)
        target = max(1, inp.param_int("target_tokens", 400))
        origin = inp.origin_text
        use_tramite = (
            inp.param_str("scorer", "overlap").strip().lower() == "tramite"
            or _protect_facts(inp.params.get("protect_facts"))
        )
        keep_score = tramite_token_keep_score if use_tramite else _word_keep_score
        # Offline: keep/drop léxico sobre el concatenado. No hay etapa de documentos
        # (eso es LongLLMLingua / C-RL). Unidad token, familia prompt.
        compressed = drop_tokens_to_budget(origin, inp.query_text, target, keep_score)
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
        out = TechniqueOutput(
            chunks=chunks,
            warnings=[
                f"{inp.method_id}: backend=offline (sin PromptCompressor); target_tokens={target}"
            ],
            extras={
                "tokens_in": count_tokens(origin),
                "target_tokens": target,
                "backend": BACKEND_OFFLINE,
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

    def _library(self, inp: TechniqueInput) -> TechniqueOutput:
        from prototipo.adapters.llmlingua.reducer import LLMLingua2Reducer

        target = int(inp.params.get("target_tokens") or 400)
        reducer = LLMLingua2Reducer(target_tokens=target)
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
                },
            )
        ]
        out = TechniqueOutput(
            chunks=chunks,
            warnings=list(reduced.warnings or []),
            extras={
                "tokens_in": count_tokens(inp.origin_text),
                "backend": BACKEND_LIBRARY,
            },
        )
        return out.stamped(
            family=self.family,
            unit=self.unit,
            extractive=True,
            method_id=inp.method_id,
            backend=BACKEND_LIBRARY,
        )
