"""Similitud semántica oración–query para poda extractiva (anteproyecto).

Paper-faithful (tesis / anteproyecto): coseno entre embeddings densos de la
consulta y de cada oración. Reusa el mismo MiniLM del stack ElMisio S3/S4
(`sentence-transformers/all-MiniLM-L6-v2`) cuando `backend=library`.

Proxy offline (tests / sin pesos): overlap léxico — ver NOTES.md.
"""

from __future__ import annotations

import math
import threading
from typing import Callable, Sequence

from prototipo.compression.offline.text import overlap_score, split_sentences
from prototipo.compression.offline.units import SentenceUnit
from prototipo.core.context import Chunk
from prototipo.runtime_infer_slots import (
    infer_parallelism,
    reset_infer_semaphores,
)

# Mismo checkpoint que ChatBot_ElMisio-GitLab/backend/App/embeddings/hf_embeddings.py
DEFAULT_MODEL = "sentence-transformers/all-MiniLM-L6-v2"
SCORER_SEMANTIC = "semantic_cosine"
SCORER_FALLBACK = "overlap_lexical"

EncodeFn = Callable[[Sequence[str]], list[list[float]]]

_model = None
_model_error: BaseException | None = None
_encode_override: EncodeFn | None = None
_model_lock = threading.Lock()


def _pruning_infer_parallel() -> int:
    return infer_parallelism("pruning", default=4)


def _infer_semaphore():
    """Compat tests: expone semáforo vía acquire (N = SLOTS_PRUNING)."""
    from prototipo.runtime_infer_slots import _semaphore

    return _semaphore("pruning")


def reset_pruning_infer_semaphore() -> None:
    """Solo tests."""
    reset_infer_semaphores()


def set_encode_override(fn: EncodeFn | None) -> None:
    """Inyecta un encoder determinista (tests CI sin pesos). None = limpiar."""
    global _encode_override
    _encode_override = fn


def reset_semantic_cache() -> None:
    """Limpia modelo lazy y override (tests)."""
    global _model, _model_error, _encode_override
    with _model_lock:
        _model = None
        _model_error = None
        _encode_override = None


def cosine(a: Sequence[float], b: Sequence[float]) -> float:
    """Coseno en [-1, 1]. Vectores vacíos o norma cero → 0.0."""
    if not a or not b or len(a) != len(b):
        return 0.0
    dot = 0.0
    na = 0.0
    nb = 0.0
    for x, y in zip(a, b):
        dot += x * y
        na += x * x
        nb += y * y
    if na <= 0.0 or nb <= 0.0:
        return 0.0
    return dot / (math.sqrt(na) * math.sqrt(nb))


def _encode_via_langchain_wrapper(emb: object, texts: list[str]) -> list[list[float]]:
    """Fallback si HuggingFaceEmbeddings no expone `.client` con `.encode`."""
    docs = emb.embed_documents(texts)  # type: ignore[attr-defined]
    return [list(map(float, row)) for row in docs]


def _load_sentence_transformer(model_name: str = DEFAULT_MODEL):
    """Carga lazy de MiniLM. Prefiere el cliente del stack S4 (un solo peso)."""
    global _model, _model_error
    if _encode_override is not None:
        return None
    with _model_lock:
        if _model is not None:
            return _model
        if _model_error is not None:
            raise _model_error
        try:
            from prototipo.adapters.elmisio.retrieval_stack import (
                cached_sentence_transformer,
            )

            shared = cached_sentence_transformer()
            if shared is not None:
                _model = shared
                return _model
        except Exception:
            pass
        try:
            from sentence_transformers import SentenceTransformer

            _model = SentenceTransformer(model_name)
            return _model
        except Exception as exc:  # ImportError, OSError (sin pesos), etc.
            _model_error = exc
            raise


def _build_pruning_encoder(model_name: str, index: int):
    """Réplica MiniLM dedicada al canal de pruning (no pelear el encode)."""
    # Réplica 0 reusa el stack S4 si está; el resto son copias propias.
    if index == 0:
        try:
            return _load_sentence_transformer(model_name)
        except Exception:
            pass
    from sentence_transformers import SentenceTransformer

    return SentenceTransformer(model_name)


def encode_texts(texts: Sequence[str], *, model_name: str = DEFAULT_MODEL) -> list[list[float]]:
    """Embeddea una lista de textos. Override de tests gana sobre MiniLM."""
    if not texts:
        return []
    if _encode_override is not None:
        return _encode_override(list(texts))
    from prototipo.runtime_infer_slots import acquire_infer_worker

    # N canales = TESIS_S5_SLOTS_PRUNING (réplicas exclusivas).
    with acquire_infer_worker(
        "pruning",
        model_name,
        lambda i: _build_pruning_encoder(model_name, i),
    ) as model:
        if hasattr(model, "encode"):
            vectors = model.encode(
                list(texts),
                normalize_embeddings=True,
                show_progress_bar=False,
                batch_size=64,
            )
            return [list(map(float, row)) for row in vectors]
        if hasattr(model, "embed_documents"):
            return _encode_via_langchain_wrapper(model, list(texts))
    raise RuntimeError("MiniLM no expone encode ni embed_documents")

def try_semantic_available(*, model_name: str = DEFAULT_MODEL) -> tuple[bool, str | None]:
    """True si hay override o MiniLM importable. No fuerza descarga si ya falló."""
    if _encode_override is not None:
        return True, None
    try:
        _load_sentence_transformer(model_name)
        return True, None
    except Exception as exc:
        return False, f"{type(exc).__name__}: {exc}"


def score_sentences_semantic(
    chunks: list[Chunk] | tuple[Chunk, ...],
    query: str,
    *,
    model_name: str = DEFAULT_MODEL,
) -> list[SentenceUnit]:
    """Split + score por coseno (un solo encode: query + oraciones)."""
    bare: list[tuple[int, str, str, int]] = []
    order = 0
    for chunk_index, chunk in enumerate(chunks):
        for sentence in split_sentences(chunk.text):
            bare.append((chunk_index, chunk.id, sentence, order))
            order += 1
    if not bare:
        return []

    # Un forward conjunto: evita 2× overhead de encode y reusa el sort por longitud.
    vectors = encode_texts([query or ""] + [row[2] for row in bare], model_name=model_name)
    query_vec = vectors[0]
    sent_vecs = vectors[1:]
    return [
        SentenceUnit(
            chunk_index=chunk_index,
            chunk_id=chunk_id,
            text=sentence,
            score=float(cosine(query_vec, vec)),
            order=ord_,
        )
        for (chunk_index, chunk_id, sentence, ord_), vec in zip(bare, sent_vecs)
    ]


def overlap_fallback_scorer(query: str, text: str) -> float:
    """Proxy documentado cuando no hay MiniLM / backend=offline."""
    return overlap_score(query, text)
