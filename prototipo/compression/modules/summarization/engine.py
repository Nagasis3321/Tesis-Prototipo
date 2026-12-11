"""Summarization query-aware (familia summarize) — C3 ElMisio.

Proceso teórico (C-RS / tesis):
  1. Recibe chunks ya filtrados (p. ej. top_n=5 del rerank).
  2. Condensa *para esa pregunta* hasta `max_tokens` (default 256).
  3. Emite un único texto condensado hacia S6.

Backends (C3 2026-12):
  - `offline` (**default oficial**): resumen **extractivo** query-aware
    (oraciones literales, scorer trámite + hechos). Cumple el veredicto
    C-RS «solo con resumen extractivo». `s5_extractive=true`.
  - `library` (opcional / experimento): seq2seq abstractivo DistilBART-EN
    (`sshleifer/distilbart-cnn-12-6`). En español suele degenerar; si pasa,
    cae al piso extractivo. No es el brazo de campaña.

Si `backend=library` y no hay transformers / pesos en caché local,
se cae a offline sin descargar nada (salvo `S5_ALLOW_MODEL_DOWNLOAD=1`).
"""

from __future__ import annotations

import os
import re
from functools import lru_cache
from typing import Optional

from prototipo.compression.contract import (
    BACKEND_LIBRARY,
    BACKEND_OFFLINE,
    FAMILY_SUMMARIZE,
    UNIT_SENTENCE,
    UNIT_TOKEN,
    TechniqueInput,
    TechniqueOutput,
)
from prototipo.compression.offline.text import count_tokens, resolve_scorer, resolved_scorer_name
from prototipo.compression.offline.units import SentenceUnit, sentences_from_chunks
from prototipo.core.context import Chunk

# DistilBART liviano (Lewis ACL 2020 / CNN). Override: params.model_name
# (p. ej. google/mt5-small para español). No se descarga en CI.
_DEFAULT_MODEL = "sshleifer/distilbart-cnn-12-6"


def _as_bool(value: object, default: bool = False) -> bool:
    if value is None or value == "":
        return default
    if isinstance(value, bool):
        return value
    return str(value).strip().lower() in {"1", "true", "yes", "si", "sí", "on"}


class SummarizationEngine:
    """Condensación query-aware. Default C3 = extractivo; library = abstractivo opcional."""

    method_id = "summarization"
    family = FAMILY_SUMMARIZE
    unit = UNIT_SENTENCE  # camino oficial extractivo; library reescribe a token
    extractive = True

    def apply(self, inp: TechniqueInput) -> TechniqueOutput:
        # Paso 0: presupuesto y backend (tesis C3: offline extractivo).
        max_tokens = max(1, inp.param_int("max_tokens", 256))
        backend = inp.param_str("backend", BACKEND_OFFLINE).lower()
        model_name = inp.param_str("model_name", _DEFAULT_MODEL)

        if backend == BACKEND_LIBRARY:
            library_out = self._try_library(inp, max_tokens=max_tokens, model_name=model_name)
            if library_out is not None:
                summary_text = (library_out.chunks[0].text if library_out.chunks else "") or ""
                if _is_degenerate_summary(
                    summary_text, inp.query_text, inp.origin_text
                ):
                    # Misma técnica C-RS: piso extractivo (scorer trámite + hechos)
                    # para no mandar "Question:" al LLM. No cambia max_tokens.
                    offline = self._offline(
                        inp,
                        max_tokens=max_tokens,
                        scorer_override="tramite",
                        prefer_facts=True,
                    )
                    offline.warnings.insert(
                        0,
                        (
                            f"{inp.method_id}: abstractivo degenerado "
                            "(eco de pregunta / vacío); piso extractivo "
                            "para calidad — sigue siendo summarization"
                        ),
                    )
                    offline.extras["library_fallback"] = True
                    offline.extras["abstractive_degenerate"] = True
                    offline.extras["requested_backend"] = BACKEND_LIBRARY
                    offline.extras["model_name"] = model_name
                    offline.extras["degenerate_preview"] = summary_text[:160]
                    return offline
                return library_out
            from prototipo.compression.require_library import raise_if_library_required

            raise_if_library_required(
                inp.method_id,
                f"modelo={model_name} sin caché local o sin transformers",
            )
            # Fallback documentado: sin pesos / sin transformers → proxy offline.
            offline = self._offline(inp, max_tokens=max_tokens)
            offline.warnings.insert(
                0,
                (
                    f"{inp.method_id}: backend=library no disponible "
                    f"(modelo={model_name} sin caché local o sin transformers); "
                    "fallback offline NO abstractivo"
                ),
            )
            offline.extras["library_fallback"] = True
            offline.extras["requested_backend"] = BACKEND_LIBRARY
            offline.extras["model_name"] = model_name
            return offline

        return self._offline(inp, max_tokens=max_tokens)

    def _try_library(
        self,
        inp: TechniqueInput,
        *,
        max_tokens: int,
        model_name: str,
    ) -> Optional[TechniqueOutput]:
        """Abstractivo seq2seq. Solo si el modelo ya está en disco (o download permitido)."""
        allow_download = os.environ.get("S5_ALLOW_MODEL_DOWNLOAD", "").strip().lower() in {
            "1",
            "true",
            "yes",
            "si",
            "sí",
        }
        summary = _abstractive_summarize(
            origin=inp.origin_text,
            query=inp.query_text,
            max_tokens=max_tokens,
            model_name=model_name,
            local_files_only=not allow_download,
        )
        if summary is None:
            return None

        chunks = [
            Chunk(
                id="summary",
                text=summary,
                score=1.0,
                metadata={
                    "source_ids": [c.id for c in inp.chunks],
                    "mode": "abstractive",
                    "model_name": model_name,
                },
            )
        ]
        used = count_tokens(summary)
        warnings = [
            f"{inp.method_id}: abstractivo query-aware ({model_name}); "
            f"tokens≈{used} (tope {max_tokens}); riesgo de alucinación / fusión de trámites"
        ]
        out = TechniqueOutput(
            chunks=chunks,
            warnings=warnings,
            extras={
                "tokens_in": count_tokens(inp.origin_text),
                "max_tokens": max_tokens,
                "mode": "abstractive",
                "model_name": model_name,
                "hallucination_risk": True,
                "library_fallback": False,
            },
        )
        # Abstractivo: familia summarize, unidad token, extractive=false.
        return out.stamped(
            family=self.family,
            unit=UNIT_TOKEN,
            extractive=False,
            method_id=inp.method_id,
            backend=BACKEND_LIBRARY,
        )

    def _offline(
        self,
        inp: TechniqueInput,
        *,
        max_tokens: int,
        scorer_override: str | None = None,
        prefer_facts: bool | None = None,
    ) -> TechniqueOutput:
        """Resumen extractivo oficial (C3) / piso post-degenerado abstractivo."""
        scorer_param = scorer_override or inp.param_str("scorer", "tramite")
        if prefer_facts is None:
            prefer_facts = _as_bool(inp.params.get("prefer_facts"), True)
        score_fn = resolve_scorer(scorer_param)
        # 1. Oraciones del top-k + score query-aware (mismo criterio léxico que RECOMP).
        items = sentences_from_chunks(inp.chunks, inp.query_text, score_fn)
        extras_base = {
            "tokens_in": count_tokens(inp.origin_text),
            "max_tokens": max_tokens,
            "mode": "extractive_query_aware",
            "abstractive": False,
            "scorer": resolved_scorer_name(scorer_param),
            "prefer_facts": bool(prefer_facts),
            "sentences_in": len(items),
            "hallucination_risk": False,
            "library_fallback": False,
            "thesis_path": "extractive_c3",
        }
        not_abs = (
            f"{inp.method_id}: backend=offline — resumen extractivo query-aware "
            "(C3 ElMisio); NO es condensación abstractiva DistilBART/BART"
        )

        if not items:
            out = TechniqueOutput(
                chunks=[],
                warnings=[not_abs],
                extras={**extras_base, "sentences_out": 0},
            )
            return out.stamped(
                family=self.family,
                unit=UNIT_SENTENCE,
                extractive=True,
                method_id=inp.method_id,
                backend=BACKEND_OFFLINE,
            )

        # 2. Empaquetar oraciones útiles hasta el presupuesto (copia literal).
        kept = _pack_useful(
            items,
            max_tokens,
            query=inp.query_text,
            prefer_facts=bool(prefer_facts),
        )
        text = " ".join(item.text.strip() for item in kept if item.text.strip())
        used = count_tokens(text)
        # 3. Un solo chunk condensado (forma de “resumen”), no rebuild multi-chunk como RECOMP.
        chunks = [
            Chunk(
                id="summary",
                text=text,
                score=1.0,
                metadata={
                    "source_ids": [c.id for c in inp.chunks],
                    "mode": "extractive_query_aware",
                },
            )
        ] if text else []
        warnings = [
            not_abs,
            f"{inp.method_id}: oraciones={len(kept)}/{len(items)}; tokens≈{used} (tope {max_tokens})",
        ]
        out = TechniqueOutput(
            chunks=chunks,
            warnings=warnings,
            extras={**extras_base, "sentences_out": len(kept)},
        )
        return out.stamped(
            family=self.family,
            unit=UNIT_SENTENCE,
            extractive=True,
            method_id=inp.method_id,
            backend=BACKEND_OFFLINE,
        )


def _env_int(name: str, default: int, *, lo: int = 1, hi: int = 2048) -> int:
    raw = (os.environ.get(name) or "").strip()
    if not raw:
        return default
    try:
        return max(lo, min(hi, int(raw)))
    except ValueError:
        return default


_EN_STOP = frozenset(
    "the and is are was were of to in for that this with not what you will "
    "from has have had but can does did which their there been would about "
    "sure doing answer question".split()
)
_ES_STOP = frozenset(
    "el la los las de del que en y a un una por para con se su sus es al lo "
    "como mas pero esta este esto son ser fue sin sobre entre desde hasta".split()
)


def _fold(text: str) -> str:
    """Minúsculas, sin acentos ni puntuación; miles `7,500`/`7.500` → `7500`."""
    import re
    import unicodedata

    s = unicodedata.normalize("NFKD", (text or "").lower())
    s = "".join(ch for ch in s if not unicodedata.combining(ch))
    s = re.sub(r"(?<=\d)[.,](?=\d{3}\b)", "", s)
    s = re.sub(r"[^a-z0-9\s]", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def _is_degenerate_summary(summary: str, query: str, origin: str = "") -> bool:
    """True si el abstractivo no aporta contexto usable.

    Casos: vacío, eco de la pregunta (exacto o aproximado), texto en inglés,
    bucles repetitivos y —si se pasa `origin`— texto que casi no comparte
    palabras con las fuentes (alucinación / modelo fuera de idioma).
    """
    from difflib import SequenceMatcher

    text = (summary or "").strip()
    if not text:
        return True
    q = (query or "").strip()
    low = text.lower()
    # DistilBART-EN a menudo devuelve solo "Question: …" sin hechos del PDF.
    if low.startswith("question:") and len(text) < max(48, int(0.6 * max(len(q), 1)) + 24):
        return True
    body = text
    for prefix in ("question:", "pregunta:", "context:", "contexto:"):
        if body.lower().startswith(prefix):
            body = body.split(":", 1)[-1].strip()
    if not body or len(body) < 24:
        return True
    if q and body.lower().rstrip(".?¿!") == q.lower().rstrip(".?¿!"):
        return True
    # Casi solo la pregunta repetida.
    if q and q.lower() in body.lower() and len(body) <= len(q) + 16:
        return True

    fb = _fold(body)
    words = fb.split()
    if any(ch in body for ch in "¼½¾"):
        return True  # basura típica de DistilBART-EN sobre texto en español
    if q:
        fq = _fold(q)
        # Arranca repitiendo la pregunta y sigue con relleno ("… The question is: …").
        if len(fq) >= 12 and fb.startswith(fq):
            return True
        # Eco aproximado (reformulación mínima de la pregunta, sin hechos nuevos).
        if fq and len(fb) <= int(len(fq) * 1.5) + 16:
            if SequenceMatcher(None, fb, fq).ratio() >= 0.82:
                return True
    if len(words) >= 5:
        en = sum(1 for w in words if w in _EN_STOP) / len(words)
        es = sum(1 for w in words if w in _ES_STOP) / len(words)
        if en >= 0.12 and en > es:
            return True
    if len(words) >= 12 and len(set(words)) / len(words) < 0.4:
        return True
    if origin and len(words) >= 6:
        src = set(_fold(origin).split())
        content = [w for w in words if len(w) >= 4 or w.isdigit()]
        if len(content) >= 4:
            hit = sum(1 for w in content if w in src)
            if hit / len(content) < 0.45:
                return True
    return False


_COST_Q = ("cuanto", "cuesta", "costo", "precio", "vale", "tarifa", "abonar", "pagar")
_WHERE_Q = ("donde", "ubicacion", "direccion", "sede", "local", "oficina")
_WHEN_Q = ("horario", "cuando", "dias", "hora", "atencion")
_MONEY_RE = re.compile(r"\$\s*\d|\d{1,3}([.,]\d{3})+|\d{4,}")


def _fact_pack_boost(text: str, query: str, *, prefer_facts: bool) -> float:
    """Empuja oraciones con hechos literales cuando la pregunta los pide."""
    if not prefer_facts:
        return 0.0
    from prototipo.compression.offline.text import fold, has_literal_fact

    q = fold(query)
    t = text or ""
    boost = 0.0
    if has_literal_fact(t):
        boost += 0.45
    if any(k in q for k in _COST_Q) and _MONEY_RE.search(t):
        boost += 1.25
    if any(k in q for k in _WHERE_Q) and (
        "http" in t.lower() or "@" in t or any(ch.isdigit() for ch in t)
    ):
        boost += 0.9
    if any(k in q for k in _WHEN_Q) and (
        ":" in t or any(w in fold(t) for w in ("lunes", "viernes", "hs", "horas"))
    ):
        boost += 0.9
    return boost


def _pack_useful(
    items: list[SentenceUnit],
    max_tokens: int,
    *,
    query: str = "",
    prefer_facts: bool = False,
) -> list[SentenceUnit]:
    """Empaca oraciones por score efectivo (score + boost de hechos) hasta max_tokens.

    Evalúa `effective_score = s.score + _fact_pack_boost(...)` sobre TODOS los
    items (no descarta `score == 0.0` antes del boost, para no perder montos,
    horarios o teléfonos que no repiten palabras de la pregunta). Si tras
    empacar las oraciones con score efectivo > 0 sobra presupuesto, rellena en
    orden original (`s.order`) sin exceder `max_tokens`.
    """
    scored = [
        (
            -(s.score + _fact_pack_boost(s.text, query, prefer_facts=prefer_facts)),
            s.order,
            s,
        )
        for s in items
    ]
    scored.sort(key=lambda row: (row[0], row[1]))

    kept: list[SentenceUnit] = []
    used = 0
    for _neg_score, _order, item in scored:
        cost = count_tokens(item.text)
        if kept and used + cost > max_tokens:
            continue
        kept.append(item)
        used += cost
        if used >= max_tokens:
            break
    if not kept and scored:
        kept = [scored[0][2]]
    # Orden de aparición original en el condensado (legibilidad; no es rebuild de chunks).
    return sorted(kept, key=lambda s: s.order)


def _local_snapshot_path(model_name: str) -> str | None:
    """Resuelve snapshot en $HF_HOME/hub o $HF_HOME (layouts viejos/nuevos)."""
    from pathlib import Path

    slug = "models--" + model_name.replace("/", "--")
    roots: list[Path] = []
    hf_home = (os.environ.get("HF_HOME") or "").strip()
    hub = (os.environ.get("HUGGINGFACE_HUB_CACHE") or "").strip()
    if hub:
        roots.append(Path(hub))
    if hf_home:
        roots.append(Path(hf_home) / "hub")
        roots.append(Path(hf_home))
    roots.append(Path("/app/.hf-cache/hub"))
    roots.append(Path("/app/.hf-cache"))
    seen: set[str] = set()
    for root in roots:
        key = str(root)
        if key in seen:
            continue
        seen.add(key)
        snaps = root / slug / "snapshots"
        if not snaps.is_dir():
            continue
        children = sorted(p for p in snaps.iterdir() if p.is_dir())
        if children:
            return str(children[-1])
    return None


def _load_seq2seq_pair(model_name: str, local_files_only: bool):
    """Carga tokenizer+modelo (una réplica)."""
    from transformers import AutoModelForSeq2SeqLM, AutoTokenizer

    try:
        tokenizer = AutoTokenizer.from_pretrained(
            model_name, local_files_only=local_files_only
        )
        model = AutoModelForSeq2SeqLM.from_pretrained(
            model_name, local_files_only=local_files_only
        )
        return tokenizer, model
    except OSError:
        local = _local_snapshot_path(model_name)
        if not local:
            raise
        tokenizer = AutoTokenizer.from_pretrained(local, local_files_only=True)
        model = AutoModelForSeq2SeqLM.from_pretrained(local, local_files_only=True)
        return tokenizer, model


@lru_cache(maxsize=2)
def _load_seq2seq(model_name: str, local_files_only: bool):
    """Compat: réplica 0 del pool (warmup/tests)."""
    from prototipo.runtime_infer_slots import get_or_create_pool

    pool = get_or_create_pool(
        "summarization",
        f"{model_name}|{int(local_files_only)}",
        lambda _i: _load_seq2seq_pair(model_name, local_files_only),
    )
    return pool.ensure_one()


def warm_seq2seq(model_name: str = _DEFAULT_MODEL) -> str:
    """Precarga N réplicas DistilBART (TESIS_S5_SLOTS_SUMMARIZATION)."""
    allow_download = os.environ.get("S5_ALLOW_MODEL_DOWNLOAD", "").strip().lower() in {
        "1",
        "true",
        "yes",
        "si",
        "sí",
    }
    from prototipo.runtime_infer_slots import get_or_create_pool

    local_only = not allow_download
    pool = get_or_create_pool(
        "summarization",
        f"{model_name}|{int(local_only)}",
        lambda _i: _load_seq2seq_pair(model_name, local_only),
    )
    pool.warm_all()
    return model_name


def _abstractive_summarize(
    *,
    origin: str,
    query: str,
    max_tokens: int,
    model_name: str,
    local_files_only: bool,
) -> Optional[str]:
    """Genera párrafo nuevo condicionado a la query. None si no hay modelo usable."""
    if not origin.strip():
        return ""
    try:
        import transformers  # noqa: F401
    except ImportError:
        return None

    from prototipo.workers.summarization_queue import (
        remote_summarization_enabled,
        summarize_via_queue,
    )

    if remote_summarization_enabled():
        # Propagar cola llena / timeout (COMPARE_BUSY aguas arriba); no soft-fail silencioso.
        return summarize_via_queue(
            origin=origin,
            query=query,
            max_tokens=max_tokens,
            model_name=model_name,
            local_files_only=local_files_only,
        )

    # Query-aware: la pregunta condiciona el encoder (no es resumen genérico del PDF).
    prompt = f"question: {query.strip()}\ncontext: {origin.strip()}" if query.strip() else origin
    from prototipo.runtime_infer_slots import acquire_infer_worker

    max_input = _env_int("TESIS_SUMM_MAX_INPUT_TOKENS", 768, lo=256, hi=1024)
    beams = _env_int("TESIS_SUMM_NUM_BEAMS", 1, lo=1, hi=4)
    # Tope de generación: params de secuencia, pero no más de lo necesario en lab.
    gen_tokens = max(16, min(int(max_tokens), _env_int("TESIS_SUMM_MAX_NEW_TOKENS", 128, lo=32, hi=256)))

    try:
        with acquire_infer_worker(
            "summarization",
            f"{model_name}|{int(local_files_only)}",
            lambda _i: _load_seq2seq_pair(model_name, local_files_only),
        ) as pair:
            tokenizer, model = pair
            inputs = tokenizer(
                prompt,
                return_tensors="pt",
                truncation=True,
                max_length=max_input,
            )
            # min_length bajo: el stop degenerado puede cortar antes de 8 tokens.
            generate_kwargs = {
                "max_new_tokens": gen_tokens,
                "min_length": 1,
                "num_beams": beams,
                "no_repeat_ngram_size": 3,
                "stopping_criteria": _degenerate_stopping_criteria(tokenizer, query),
            }
            if beams > 1:
                generate_kwargs["early_stopping"] = True
            generated = model.generate(**inputs, **generate_kwargs)
            text = tokenizer.decode(generated[0], skip_special_tokens=True).strip()
    except Exception:  # noqa: BLE001
        return None
    return text


def _is_early_garbage_prefix(partial: str, query: str) -> bool:
    """Basura ya evidente a mitad de generación (no usa la regla 'muy corto')."""
    text = (partial or "").strip()
    if len(text) < 18:
        return False
    if any(ch in text for ch in "¼½¾"):
        return True
    low = text.lower()
    if low.startswith("question:"):
        body = text.split(":", 1)[-1].strip()
        fq = _fold(query)
        fb = _fold(body)
        if fq and (fb == fq or fb.startswith(fq)):
            # "Question: <pregunta>" sola, o seguida de relleno en inglés.
            # Prefijo "Question: " ≈ 10 chars: con eso ya alcanza para cortar el eco.
            if len(fb) <= len(fq) + 12 and len(text) >= len(query) + 10:
                return True
            rest = body
            if len(body) >= max(8, int(len(query) * 0.7)):
                rest = body[min(len(body), len(query)) :].lstrip(" .?¿!:")
            rest_l = rest.lower().strip()
            if rest_l.startswith(("the ", "this ", "that ", "a ", "an ", "i ")):
                return True
            if "the question" in rest_l or "the answer" in rest_l:
                return True
    words = _fold(text).split()
    if len(words) >= 10:
        en = sum(1 for w in words if w in _EN_STOP) / len(words)
        es = sum(1 for w in words if w in _ES_STOP) / len(words)
        if en >= 0.18 and en > es:
            return True
    return False


def _degenerate_stopping_criteria(tokenizer, query: str):
    """Corta DistilBART apenas el prefijo ya es basura (Question:/eco/inglés).

    No recorta `max_new_tokens`: si el resumen es bueno, llega hasta el tope.
    Si es basura, evita gastar 2–5 s generando el resto antes del piso extractivo.
    """
    from transformers import StoppingCriteria, StoppingCriteriaList

    class _StopDegenerate(StoppingCriteria):
        def __init__(self) -> None:
            self._check_after = 12

        def __call__(self, input_ids, scores, **kwargs):  # noqa: ANN001
            # encoder-decoder: input_ids = tokens del decoder generados hasta ahora
            if input_ids is None or input_ids.shape[-1] < self._check_after:
                return False
            try:
                partial = tokenizer.decode(input_ids[0], skip_special_tokens=True)
            except Exception:  # noqa: BLE001
                return False
            return _is_early_garbage_prefix(partial, query)

    return StoppingCriteriaList([_StopDegenerate()])
