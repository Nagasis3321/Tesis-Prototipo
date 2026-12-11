"""Adapter LLMLingua-2 → ContextReducer. El núcleo no importa llmlingua.

Camino paper-faithful (Pan et al., Findings ACL 2024):
  PromptCompressor(model_name=..., use_llmlingua2=True)
  → clasificador token-level extractivo, task-agnostic.

NO usar PromptCompressor() sin use_llmlingua2: eso es LLMLingua-1
(perplejidad causal / question-aware), no el paper de esta ficha.
"""

from __future__ import annotations

import os
import threading
import time
from contextlib import contextmanager
from typing import Any, Iterator, Optional, Sequence

from prototipo.core.context import (
    CandidateSet,
    Query,
    ReducedContext,
    RepresentationKind,
)
from prototipo.core.ports import TokenCounter

# Modelo chico multilingual del paper (mBERT MeetingBank). Alternativa large:
# microsoft/llmlingua-2-xlm-roberta-large-meetingbank
DEFAULT_LLMLINGUA2_MODEL = (
    "microsoft/llmlingua-2-bert-base-multilingual-cased-meetingbank"
)

_COMPRESSORS: dict[tuple[str, str], Any] = {}
_COMPRESSOR_LOCK = threading.Lock()


def reset_prompt_compressor_cache() -> None:
    """Solo tests: evita que un mock de PromptCompressor quede en el proceso."""
    with _COMPRESSOR_LOCK:
        _COMPRESSORS.clear()
    try:
        from prototipo.runtime_infer_slots import reset_infer_semaphores

        reset_infer_semaphores()
    except Exception:
        pass


def _llmlingua2_max_batch() -> int:
    """Batch de ventanas; default 8 en KVM8 (pad_trim mitiga padding)."""
    raw = (os.environ.get("TESIS_LLMLINGUA2_MAX_BATCH") or "8").strip()
    try:
        return max(1, min(16, int(raw)))
    except ValueError:
        return 8


def _llmlingua2_pool_size() -> int:
    raw = (os.environ.get("TESIS_LLMLINGUA2_POOL_SIZE") or "").strip()
    if raw.isdigit():
        return max(1, min(16, int(raw)))
    from prototipo.runtime_infer_slots import infer_parallelism

    return infer_parallelism("llmlingua")


def _install_pad_trim(compressor: Any) -> None:
    """Recorta padding real en forward y rellena logits a L original.

    Misma decisión keep/drop (máscara ignora PAD); ahorra FLOPs en CPU.
    """
    model = getattr(compressor, "model", None)
    if model is None or getattr(model, "_tesis_pad_trim", False):
        return
    orig_forward = model.forward

    def _forward(*args: Any, **kwargs: Any):
        import torch

        input_ids = kwargs.get("input_ids")
        attention_mask = kwargs.get("attention_mask")
        token_type_ids = kwargs.get("token_type_ids")
        if input_ids is None and args:
            input_ids = args[0]
        if attention_mask is None or input_ids is None:
            return orig_forward(*args, **kwargs)
        if not hasattr(attention_mask, "sum"):
            return orig_forward(*args, **kwargs)
        orig_len = int(attention_mask.size(-1))
        lengths = attention_mask.sum(dim=-1)
        max_len = int(lengths.max().item()) if lengths.numel() else orig_len
        max_len = max(1, min(orig_len, max_len))
        if max_len >= orig_len:
            return orig_forward(*args, **kwargs)
        kwargs = dict(kwargs)
        kwargs["input_ids"] = input_ids[:, :max_len]
        kwargs["attention_mask"] = attention_mask[:, :max_len]
        if token_type_ids is not None and hasattr(token_type_ids, "size"):
            kwargs["token_type_ids"] = token_type_ids[:, :max_len]
        if args:
            args = (kwargs.pop("input_ids"),) + tuple(args[1:])
        out = orig_forward(*args, **kwargs)
        logits = getattr(out, "logits", None)
        if logits is None and isinstance(out, (tuple, list)) and out:
            logits = out[0]
        if logits is None or not hasattr(logits, "size"):
            return out
        if int(logits.size(1)) >= orig_len:
            return out
        pad = logits.new_zeros(
            (logits.size(0), orig_len - int(logits.size(1))) + tuple(logits.shape[2:])
        )
        padded = torch.cat([logits, pad], dim=1)
        if hasattr(out, "logits"):
            try:
                out.logits = padded
                return out
            except Exception:
                pass
        if isinstance(out, tuple):
            return (padded,) + tuple(out[1:])
        return padded

    model.forward = _forward  # type: ignore[method-assign]
    model._tesis_pad_trim = True


def _build_prompt_compressor(model_name: str, device_map: str) -> Any:
    from llmlingua import PromptCompressor  # type: ignore

    batch = _llmlingua2_max_batch()
    kwargs: dict[str, Any] = {
        "model_name": str(model_name or DEFAULT_LLMLINGUA2_MODEL),
        "use_llmlingua2": True,
        "device_map": str(device_map or "cpu"),
    }
    try:
        compressor = PromptCompressor(
            **kwargs,
            llmlingua2_config={"max_batch_size": batch},
        )
    except TypeError:
        compressor = PromptCompressor(**kwargs)
        for attr in ("max_batch_size", "llmlingua2_max_batch_size"):
            if hasattr(compressor, attr):
                try:
                    setattr(compressor, attr, batch)
                except Exception:
                    pass
    _install_pad_trim(compressor)
    return compressor


def get_prompt_compressor(
    model_name: str = DEFAULT_LLMLINGUA2_MODEL,
    device_map: str = "cpu",
) -> Any:
    """Réplica 0 del pool (compat warmup/tests). Preferir `borrow_prompt_compressor`."""
    from prototipo.runtime_infer_slots import get_or_create_pool

    key = f"{model_name or DEFAULT_LLMLINGUA2_MODEL}|{device_map or 'cpu'}"
    pool = get_or_create_pool(
        "llmlingua",
        key,
        lambda _i: _build_prompt_compressor(model_name, device_map),
        size=_llmlingua2_pool_size(),
    )
    return pool.ensure_one()


def warm_prompt_compressor_pool(
    model_name: str = DEFAULT_LLMLINGUA2_MODEL,
    device_map: str = "cpu",
) -> int:
    """Materializa las N réplicas del pool (warmup)."""
    from prototipo.runtime_infer_slots import get_or_create_pool

    key = f"{model_name or DEFAULT_LLMLINGUA2_MODEL}|{device_map or 'cpu'}"
    pool = get_or_create_pool(
        "llmlingua",
        key,
        lambda _i: _build_prompt_compressor(model_name, device_map),
        size=_llmlingua2_pool_size(),
    )
    return len(pool.warm_all())


@contextmanager
def borrow_prompt_compressor(
    model_name: str = DEFAULT_LLMLINGUA2_MODEL,
    device_map: str = "cpu",
) -> Iterator[Any]:
    """Canal exclusivo: cupo llmlingua + réplica PromptCompressor del pool."""
    from prototipo.runtime_infer_slots import acquire_infer_worker

    key = f"{model_name or DEFAULT_LLMLINGUA2_MODEL}|{device_map or 'cpu'}"
    with acquire_infer_worker(
        "llmlingua",
        key,
        lambda _i: _build_prompt_compressor(model_name, device_map),
        size=_llmlingua2_pool_size(),
    ) as compressor:
        yield compressor


def _as_int_list(value: Any) -> list[int]:
    """Acepta list[int], tupla o string '0,2,3' para force_context_ids."""
    if value is None or value == "":
        return []
    if isinstance(value, str):
        parts = [p.strip() for p in value.replace(";", ",").split(",") if p.strip()]
        return [int(p) for p in parts]
    if isinstance(value, (list, tuple)):
        return [int(x) for x in value]
    return [int(value)]


class LLMLingua2Reducer:
    """Strategy S5 paper-faithful. Compresión extractiva task-agnostic.

    `requires_query` en el puerto ContextReducer es histórico del registro:
    el motor S5 puede pasar query, pero este adapter **no condiciona** la
    poda a la pregunta (modo Pan 2024). Para coarse-to-fine question-aware
    usar LongLLMLingua / cadena rerank→llmlingua2, no este flag.
    """

    method_id = "llmlingua2"
    requires_query = False

    def __init__(
        self,
        target_tokens: int = 550,
        rate: Optional[float] = None,
        model_name: str = DEFAULT_LLMLINGUA2_MODEL,
        force_context_ids: Optional[Sequence[int]] = None,
        use_context_level_filter: bool = False,
        force_tokens: Optional[Sequence[str]] = None,
        force_reserve_digit: bool = True,
        device_map: str = "cpu",
    ):
        self.target_tokens = target_tokens
        self.rate = rate
        self.model_name = model_name
        self.force_context_ids = list(force_context_ids or [])
        # False = solo filtro token-level (alineado al paper fino / task-agnostic).
        # True activa etapa de documentos (más cerca de LongLLMLingua coarse).
        self.use_context_level_filter = bool(use_context_level_filter)
        self.force_tokens = (
            list(force_tokens)
            if force_tokens is not None
            else ["\n", ".", "?", "!", ":", "$", "-"]
        )
        self.force_reserve_digit = bool(force_reserve_digit)
        self.device_map = device_map

    def reduce(
        self,
        candidates: CandidateSet,
        query: Optional[Query],
        budget: Optional[int],
        token_counter: TokenCounter,
    ) -> ReducedContext:
        # Import perezoso: core/ y tests offline nunca cargan pesos.
        try:
            import llmlingua  # noqa: F401
        except ImportError as exc:
            raise ImportError(
                "LLMLingua no está instalado. "
                "pip install llmlingua — ver prototipo/docs/receta-adopcion-biblioteca.md"
            ) from exc

        t0 = time.perf_counter()
        context = [c.text for c in candidates.chunks]
        origin = "\n\n".join(context)
        tokens_in = token_counter.count(origin)
        target = budget if budget is not None else self.target_tokens

        if self.rate is None and tokens_in <= target:
            return ReducedContext(
                kind=RepresentationKind.TEXT,
                text=origin,
                method_id=self.method_id,
                params={
                    "target_tokens": target,
                    "rate": self.rate,
                    "model_name": self.model_name,
                    "use_llmlingua2": True,
                    "task_agnostic": True,
                    "force_context_ids": list(self.force_context_ids),
                    "use_context_level_filter": self.use_context_level_filter,
                    "no_compression_needed": True,
                },
                tokens_in=tokens_in,
                tokens_out=tokens_in,
                ratio=1.0,
                latency_ms=0,
                warnings=[
                    f"llmlingua2: no_compression_needed (tokens_in={tokens_in} <= target={target}); "
                    "se devuelve contexto original intacto sin invocar PromptCompressor"
                ],
            )

        # Sin S5_ALLOW_MODEL_DOWNLOAD: no colgar en HuggingFace (Docker local).
        allow_download = os.environ.get("S5_ALLOW_MODEL_DOWNLOAD", "").strip().lower() in {
            "1",
            "true",
            "yes",
            "si",
            "sí",
        }
        prev_env: dict[str, str | None] = {}
        if not allow_download:
            for key in ("HF_HUB_OFFLINE", "TRANSFORMERS_OFFLINE"):
                prev_env[key] = os.environ.get(key)
                os.environ[key] = "1"

        try:
            # Paso 2 — compress_prompt con use_llmlingua2 despacha a
            # compress_prompt_llmlingua2: keep/drop token-level, sin question.
            # instruction/question vacíos = task-agnostic (no LongLLMLingua).
            kwargs: dict[str, Any] = {
                "context": context,
                "instruction": "",
                "question": "",
                "force_context_ids": self.force_context_ids,
                "use_context_level_filter": self.use_context_level_filter,
                "use_token_level_filter": True,
                "force_tokens": self.force_tokens,
                "force_reserve_digit": self.force_reserve_digit,
            }
            if self.rate is not None:
                kwargs["rate"] = self.rate
            else:
                kwargs["target_token"] = target

            # query se ignora a propósito (task-agnostic). Queda en firma del puerto.
            _ = query

            # Admin topology: cola Redis → worker; si no, pool local in-process.
            from prototipo.workers.llmlingua_queue import (
                compress_via_queue,
                remote_llmlingua_enabled,
            )

            if remote_llmlingua_enabled():
                out = compress_via_queue(
                    context=context,
                    target_token=None if self.rate is not None else target,
                    rate=self.rate,
                    force_context_ids=self.force_context_ids,
                    use_context_level_filter=self.use_context_level_filter,
                    force_tokens=self.force_tokens,
                    force_reserve_digit=self.force_reserve_digit,
                    model_name=self.model_name,
                )
            else:
                with borrow_prompt_compressor(
                    self.model_name, self.device_map
                ) as compressor:
                    out = compressor.compress_prompt(**kwargs)
        finally:
            for key, value in prev_env.items():
                if value is None:
                    os.environ.pop(key, None)
                else:
                    os.environ[key] = value

        compressed = out.get("compressed_prompt") or out.get("compressed_prompt_list") or ""
        if isinstance(compressed, list):
            compressed = "\n".join(str(x) for x in compressed)
        tokens_out = int(out.get("compressed_tokens") or token_counter.count(str(compressed)))
        origin_tokens = int(out.get("origin_tokens") or tokens_in)
        ratio = (tokens_out / origin_tokens) if origin_tokens else 1.0
        return ReducedContext(
            kind=RepresentationKind.TEXT,
            text=str(compressed),
            method_id=self.method_id,
            params={
                "target_tokens": target,
                "rate": self.rate,
                "model_name": self.model_name,
                "use_llmlingua2": True,
                "task_agnostic": True,
                "force_context_ids": list(self.force_context_ids),
                "use_context_level_filter": self.use_context_level_filter,
            },
            tokens_in=origin_tokens,
            tokens_out=tokens_out,
            ratio=ratio,
            latency_ms=int((time.perf_counter() - t0) * 1000),
            warnings=[
                "llmlingua2: backend=library PromptCompressor(use_llmlingua2=True); "
                "task-agnostic (sin condicionar a la pregunta)"
            ],
        )
