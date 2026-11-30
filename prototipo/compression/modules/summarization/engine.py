"""Summarization abstractiva query-aware (familia summarize).

Proceso teórico (C-RS / tesis):
  1. Recibe chunks ya filtrados (p. ej. top_n=5 del rerank).
  2. Condensa *para esa pregunta* hasta `max_tokens` (default 256).
  3. Emite un único texto condensado hacia S6.

Backends:
  - `library` (default de tesis): seq2seq abstractivo
    (`sshleifer/distilbart-cnn-12-6`, override con `model_name`).
    Genera tokens nuevos → `s5_extractive=false`. Riesgo: alucinación /
    fusión de trámites (ver NOTES).
  - `offline`: proxy **extractivo** determinista (NO abstractivo) para CI.
    Copia oraciones útiles; avisa en warnings/extras.

Si `backend=library` y no hay transformers / pesos en caché local,
se cae a offline sin descargar nada (salvo `S5_ALLOW_MODEL_DOWNLOAD=1`).
"""

from __future__ import annotations

import os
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


class SummarizationEngine:
    """Condensación query-aware. Library = abstractivo; offline = proxy extractivo."""

    method_id = "summarization"
    family = FAMILY_SUMMARIZE
    unit = UNIT_TOKEN  # abstractivo genera tokens; offline reescribe unit en stamp
    extractive = False

    def apply(self, inp: TechniqueInput) -> TechniqueOutput:
        # Paso 0: presupuesto y backend (tesis: library; CI: offline o fallback).
        max_tokens = max(1, inp.param_int("max_tokens", 256))
        backend = inp.param_str("backend", BACKEND_LIBRARY).lower()
        model_name = inp.param_str("model_name", _DEFAULT_MODEL)

        if backend == BACKEND_LIBRARY:
            library_out = self._try_library(inp, max_tokens=max_tokens, model_name=model_name)
            if library_out is not None:
                return library_out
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

    def _offline(self, inp: TechniqueInput, *, max_tokens: int) -> TechniqueOutput:
        """Proxy CI: extractivo determinista. Claramente NO abstractivo."""
        scorer_param = inp.param_str("scorer", "overlap")
        score_fn = resolve_scorer(scorer_param)
        # 1. Oraciones del top-k + score query-aware (mismo criterio léxico que RECOMP).
        items = sentences_from_chunks(inp.chunks, inp.query_text, score_fn)
        extras_base = {
            "tokens_in": count_tokens(inp.origin_text),
            "max_tokens": max_tokens,
            "mode": "offline_proxy_not_abstractive",
            "abstractive": False,
            "scorer": resolved_scorer_name(scorer_param),
            "sentences_in": len(items),
            "hallucination_risk": False,
            "library_fallback": False,
        }
        not_abs = (
            f"{inp.method_id}: backend=offline — proxy extractivo determinista; "
            "NO es condensación abstractiva (sin BART/mT5)"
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
        kept = _pack_useful(items, max_tokens)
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
                    "mode": "offline_proxy_not_abstractive",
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


def _pack_useful(items: list[SentenceUnit], max_tokens: int) -> list[SentenceUnit]:
    """Copia oraciones con score>0 hasta el tope; si todas son 0, toma las top por orden."""
    useful = [item for item in items if item.score > 0.0]
    pool = useful if useful else list(items)
    ranked = sorted(pool, key=lambda s: (-s.score, s.order))
    kept: list[SentenceUnit] = []
    used = 0
    for item in ranked:
        cost = count_tokens(item.text)
        if kept and used + cost > max_tokens:
            continue
        kept.append(item)
        used += cost
        if used >= max_tokens:
            break
    if not kept and ranked:
        kept = [ranked[0]]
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


@lru_cache(maxsize=2)
def _load_seq2seq(model_name: str, local_files_only: bool):
    """Carga perezosa tokenizer+modelo. Cache en proceso; no toca Docker."""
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


def warm_seq2seq(model_name: str = _DEFAULT_MODEL) -> str:
    """Precarga tokenizer+modelo en el lru_cache del proceso. No resume."""
    allow_download = os.environ.get("S5_ALLOW_MODEL_DOWNLOAD", "").strip().lower() in {
        "1",
        "true",
        "yes",
        "si",
        "sí",
    }
    _load_seq2seq(model_name, local_files_only=not allow_download)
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

    try:
        tokenizer, model = _load_seq2seq(model_name, local_files_only)
    except Exception:  # noqa: BLE001
        return None

    # Query-aware: la pregunta condiciona el encoder (no es resumen genérico del PDF).
    prompt = f"question: {query.strip()}\ncontext: {origin.strip()}" if query.strip() else origin
    # DistilBART tolera ~1024; recortar entrada evita OOM en prototipo.
    inputs = tokenizer(
        prompt,
        return_tensors="pt",
        truncation=True,
        max_length=1024,
    )
    # max_new_tokens acota la condensación abstractiva al presupuesto S5.
    generated = model.generate(
        **inputs,
        max_new_tokens=max_tokens,
        min_length=min(8, max_tokens),
        num_beams=2,
        early_stopping=True,
        no_repeat_ngram_size=3,
    )
    text = tokenizer.decode(generated[0], skip_special_tokens=True).strip()
    return text
