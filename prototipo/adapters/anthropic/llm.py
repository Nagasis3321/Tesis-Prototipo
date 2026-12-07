"""S6 LlmClient: Anthropic Claude. No se monta en POST /answer/ de ElMisio."""

from __future__ import annotations

import logging
import threading
import time
from typing import Any

from prototipo.core.context import LlmResult, PackedPrompt
from prototipo.secrets import (
    anthropic_api_key,
    anthropic_max_tokens,
    anthropic_model,
    anthropic_prompt_cache,
)

_LOG = logging.getLogger(__name__)

_CONTEXT_PREFIX = "Contexto de documentos"


def packed_to_anthropic(prompt: PackedPrompt) -> tuple[str, list[dict[str, str]]]:
    """Separa system (plantilla + contexto) del hilo user/assistant."""
    template, context = split_system_parts(prompt)
    system = "\n\n".join(part for part in (template, context) if part)
    conv: list[dict[str, str]] = []
    for turn in prompt.messages:
        if turn.role == "system":
            continue
        role = "assistant" if turn.role == "assistant" else "user"
        if conv and conv[-1]["role"] == role:
            conv[-1]["content"] = conv[-1]["content"] + "\n\n" + turn.content
        else:
            conv.append({"role": role, "content": turn.content})
    if conv and conv[0]["role"] != "user":
        conv.insert(0, {"role": "user", "content": "."})
    if not conv:
        conv = [{"role": "user", "content": ""}]
    return system, conv


def split_system_parts(prompt: PackedPrompt) -> tuple[str, str]:
    """Plantilla ElMisio vs contexto de documentos (varía por técnica)."""
    template_parts: list[str] = []
    context_parts: list[str] = []
    for turn in prompt.messages:
        if turn.role != "system" or not turn.content:
            continue
        if turn.content.startswith(_CONTEXT_PREFIX):
            context_parts.append(turn.content)
        else:
            template_parts.append(turn.content)
    return "\n\n".join(template_parts), "\n\n".join(context_parts)


def anthropic_system_param(
    prompt: PackedPrompt, *, cache: bool = True
) -> str | list[dict[str, Any]] | None:
    """System de la API: plantilla (cache) + contexto de esa técnica (si hay).

    No manda bloques vacíos. El contexto NO se cachea: cambia por técnica.
    """
    template, context = split_system_parts(prompt)
    if not template and not context:
        return None
    if not cache or not template:
        joined = "\n\n".join(part for part in (template, context) if part)
        return joined or None
    blocks: list[dict[str, Any]] = [
        {
            "type": "text",
            "text": template,
            "cache_control": {"type": "ephemeral"},
        }
    ]
    if context:
        blocks.append({"type": "text", "text": context})
    return blocks


def compare_anthropic_payload(
    prompt: PackedPrompt, *, cache: bool = True
) -> tuple[Any, list[dict[str, Any]]]:
    """S6: plantilla + historial + pregunta en prefijo cacheable; contexto S5 al final.

    Las 3 técnicas del compare comparten plantilla, historial y pregunta.
    Solo cambia el bloque de documentos (identity sin recortar, el resto
    comprimido). Ese bloque va después del cache para no invalidar el prefijo.
    """
    template, context = split_system_parts(prompt)
    _joined, conv = packed_to_anthropic(prompt)
    if not cache:
        return anthropic_system_param(prompt, cache=False), conv

    system: list[dict[str, Any]] | None = None
    if template.strip():
        system = [
            {
                "type": "text",
                "text": template,
                "cache_control": {"type": "ephemeral"},
            }
        ]
    messages: list[dict[str, Any]] = [dict(row) for row in (conv or [{"role": "user", "content": ""}])]
    if len(messages) >= 2:
        hist = messages[-2]
        text = hist.get("content") or ""
        if isinstance(text, str) and text.strip():
            hist["content"] = [
                {
                    "type": "text",
                    "text": text,
                    "cache_control": {"type": "ephemeral"},
                }
            ]
    last = messages[-1]
    question = last.get("content") or ""
    if isinstance(question, str):
        blocks: list[dict[str, Any]] = [
            {
                "type": "text",
                "text": question,
                "cache_control": {"type": "ephemeral"},
            }
        ]
        if context.strip():
            blocks.append({"type": "text", "text": context})
        last["content"] = blocks
    return system, messages


def anthropic_messages_param(
    prompt: PackedPrompt, *, cache: bool = True
) -> list[dict[str, Any]]:
    """Historial + pregunta (+ contexto S5 al final si hay). Ver compare_anthropic_payload."""
    _system, messages = compare_anthropic_payload(prompt, cache=cache)
    return messages


class AnthropicClaudeClient:
    name = "claude"
    accepts_embeddings = False

    def __init__(
        self,
        model: str | None = None,
        *,
        max_tokens: int | None = None,
        temperature: float = 0.3,
    ):
        self.model = model or anthropic_model()
        self.name = "haiku" if "haiku" in self.model.lower() else "claude"
        self.max_tokens = (
            int(max_tokens) if max_tokens is not None else anthropic_max_tokens()
        )
        self.temperature = temperature
        self._lock = threading.Lock()
        self._client = None
        self.last_stream_result: LlmResult | None = None

    def complete(self, prompt: PackedPrompt) -> LlmResult:
        api_key = anthropic_api_key()
        if not api_key:
            raise RuntimeError("ANTHROPIC_API_KEY no está configurada.")
        try:
            from anthropic import Anthropic  # noqa: F401
        except ImportError as exc:
            raise RuntimeError(
                "Falta el paquete anthropic. Instalá: pip install anthropic"
            ) from exc

        from prototipo.adapters.anthropic.limits import (
            anthropic_call_slot,
            anthropic_max_retries,
            http_status as _limits_http_status,
            is_rate_or_server_error as _limits_is_rate,
            retry_backoff_seconds,
        )

        client = self._http_client(api_key)
        models = _model_candidates(self.model)
        cache = anthropic_prompt_cache()
        last_error: Exception | None = None
        t0 = time.perf_counter()
        response = None
        used_model = self.model
        retry_count = 0
        backoff_ms = 0
        http_errors: list[dict[str, Any]] = []
        max_retries = anthropic_max_retries()
        anthropic_queue_ms = 0.0
        with anthropic_call_slot(where="llm.complete") as slot_meta:
            anthropic_queue_ms = float(slot_meta.get("anthropic_queue_wait_ms") or 0.0)
            for model in models:
                try:
                    response = self._create_message(client, model, prompt, cache=cache)
                    used_model = model
                    self.model = model
                    break
                except Exception as exc:
                    last_error = exc
                    status = _limits_http_status(exc) or _http_status(exc)
                    http_errors.append(
                        {"model": model, "status": status, "error": _exc_label(exc)}
                    )
                    if _limits_is_rate(exc) or _is_rate_or_server_error(exc):
                        recovered = False
                        for _ in range(max_retries):
                            wait_s = retry_backoff_seconds(retry_count, exc)
                            retry_count += 1
                            backoff_ms += int(wait_s * 1000)
                            _LOG.warning(
                                "Claude HTTP %s; reintento #%s en %.1fs",
                                status,
                                retry_count,
                                wait_s,
                            )
                            time.sleep(wait_s)
                            try:
                                response = self._create_message(
                                    client, model, prompt, cache=cache
                                )
                                used_model = model
                                self.model = model
                                recovered = True
                                break
                            except Exception as retry_exc:
                                last_error = retry_exc
                                exc = retry_exc
                                status = _limits_http_status(retry_exc) or _http_status(
                                    retry_exc
                                )
                                http_errors.append(
                                    {
                                        "model": model,
                                        "status": status,
                                        "error": _exc_label(retry_exc),
                                    }
                                )
                                if not (
                                    _limits_is_rate(retry_exc)
                                    or _is_rate_or_server_error(retry_exc)
                                ):
                                    break
                        if recovered:
                            break
                    if cache and _is_cache_rejected(exc):
                        _LOG.info("Claude rechazó prompt cache; se reintenta sin cache")
                        cache = False
                        retry_count += 1
                        try:
                            response = self._create_message(
                                client, model, prompt, cache=False
                            )
                            used_model = model
                            self.model = model
                            break
                        except Exception as retry_exc:
                            last_error = retry_exc
                            if not _is_missing_model(retry_exc):
                                raise
                            continue
                    if not _is_missing_model(exc) and not (
                        _limits_is_rate(exc) or _is_rate_or_server_error(exc)
                    ):
                        raise
                    if _is_missing_model(exc):
                        continue
                    if response is None and not (
                        _limits_is_rate(exc) or _is_rate_or_server_error(exc)
                    ):
                        raise
            if response is None:
                raise last_error or RuntimeError("Claude no devolvió una respuesta.")
        latency_ms = int((time.perf_counter() - t0) * 1000)
        from prototipo.generation.answer_format import sanitize_citizen_answer

        text = sanitize_citizen_answer(_content_text(response))
        usage = getattr(response, "usage", None)
        tokens_in = getattr(usage, "input_tokens", None) if usage else None
        tokens_out = getattr(usage, "output_tokens", None) if usage else None
        cache_creation = _usage_int(usage, "cache_creation_input_tokens")
        cache_read = _usage_int(usage, "cache_read_input_tokens")
        llm_tok_s = None
        if tokens_out and latency_ms > 0:
            llm_tok_s = round(float(tokens_out) / (latency_ms / 1000.0), 2)
        cost_cache_usd = None
        try:
            from prototipo.evaluation.cost_model import cost_usd

            provider = "claude_haiku" if "haiku" in used_model.lower() else "claude_sonnet"
            priced = cost_usd(
                int(tokens_in or 0),
                int(tokens_out or 0),
                provider=provider,
                cache_creation_input_tokens=int(cache_creation or 0),
                cache_read_input_tokens=int(cache_read or 0),
            )
            cost_cache_usd = priced.get("usd_total")
        except Exception:
            pass
        extras: dict[str, Any] = {
            # Con complete()+chunk: ttft ≈ tiempo hasta respuesta API completa.
            "ttft_ms": latency_ms,
            "llm_tok_s": llm_tok_s,
            "llm_retry_count": retry_count,
            "llm_retry_backoff_ms": backoff_ms,
            "anthropic_queue_wait_ms": int(anthropic_queue_ms),
            "cache_creation_input_tokens": cache_creation,
            "cache_read_input_tokens": cache_read,
            "cost_claude_cache_usd": cost_cache_usd,
        }
        if http_errors:
            extras["llm_http_errors"] = http_errors
        return LlmResult(
            text=text,
            tokens_in=tokens_in,
            tokens_out=tokens_out,
            latency_ms=latency_ms,
            model=used_model,
            provider="anthropic",
            extras=extras,
        )

    def stream(self, prompt: PackedPrompt):
        """Emite chunks para SSE (A/B/C).

        Con SDK Anthropic viejo (p. ej. 1.9 en imagen local) `messages.stream`
        puede colgar sin error. Usamos `complete()` + partición de texto: el
        wire SSE sigue siendo `answer_delta` / `answer_done` por brazo.
        """
        from prototipo.core.identity import text_stream_chunks

        result = self.complete(prompt)
        self.last_stream_result = result
        for chunk in text_stream_chunks(result.text or ""):
            yield chunk

    def _create_message(
        self,
        client: Any,
        model: str,
        prompt: PackedPrompt,
        *,
        cache: bool,
    ):
        kwargs = self._message_kwargs(model, prompt, cache=cache)
        return client.messages.create(**kwargs)

    def _message_kwargs(
        self,
        model: str,
        prompt: PackedPrompt,
        *,
        cache: bool,
    ) -> dict[str, Any]:
        system, messages = compare_anthropic_payload(prompt, cache=cache)
        kwargs: dict[str, Any] = {
            "model": model,
            "max_tokens": self.max_tokens,
            "messages": messages,
        }
        # Anthropic SDK ≥1.5 eliminó `temperature` de Messages.create.
        # self.temperature se conserva por compat de constructor/tests.
        if system:
            kwargs["system"] = system
        return kwargs

    def _http_client(self, api_key: str):
        from anthropic import Anthropic

        with self._lock:
            if self._client is None:
                http_client = _shared_http_client()
                kwargs: dict[str, Any] = {
                    "api_key": api_key,
                    # Reintentos los maneja complete() (Retry-After + jitter).
                    "max_retries": 0,
                    # Cola local Anthropic + retries: 45s cortaba compares válidos.
                    "timeout": 90.0,
                }
                if http_client is not None:
                    kwargs["http_client"] = http_client
                self._client = Anthropic(**kwargs)
            return self._client


_HTTP_LOCK = threading.Lock()
_HTTP_CLIENT = None


def _shared_http_client():
    """Cliente HTTP compartido para las 3 llamadas paralelas (pool ≥3).

    Anthropic SDK reciente importa `httpx2`; un `httpx.Client` clásico
    dispara TypeError y Claude nunca responde (el chat queda en loading).
    """
    global _HTTP_CLIENT
    httpx_mod = _httpx_for_anthropic()
    if httpx_mod is None:
        return None
    with _HTTP_LOCK:
        if _HTTP_CLIENT is None:
            limits_cls = getattr(httpx_mod, "Limits", None)
            kwargs: dict[str, Any] = {"timeout": 45.0}
            if limits_cls is not None:
                # ≥ 3×COMPARE_MAX_INFLIGHT + jueces RAGAS (default cupo 4 → 16+).
                import os

                try:
                    inflight = max(1, int(os.environ.get("TESIS_COMPARE_MAX_INFLIGHT") or "4"))
                except ValueError:
                    inflight = 4
                try:
                    judges = max(1, int(os.environ.get("TESIS_RAGAS_MAX_INFLIGHT") or "3"))
                except ValueError:
                    judges = 3
                pool = max(16, min(64, 3 * inflight + judges + 4))
                kwargs["limits"] = limits_cls(
                    max_connections=pool,
                    max_keepalive_connections=min(pool, 32),
                )
            _HTTP_CLIENT = httpx_mod.Client(**kwargs)
        return _HTTP_CLIENT


def _httpx_for_anthropic():
    """Preferir httpx2 (SDK Anthropic ≥0.x con httpx2); si no, httpx."""
    try:
        import httpx2 as httpx_mod  # type: ignore

        return httpx_mod
    except ImportError:
        pass
    try:
        import httpx as httpx_mod

        return httpx_mod
    except ImportError:
        return None


def _content_text(response: Any) -> str:
    blocks = getattr(response, "content", None) or []
    parts: list[str] = []
    for block in blocks:
        text = getattr(block, "text", None)
        if text:
            parts.append(str(text))
        elif isinstance(block, dict) and block.get("text"):
            parts.append(str(block["text"]))
    return "\n".join(parts).strip()


# Modelos vivos (Anthropic retiró 3.x / sonnet-4-20250514 para varias cuentas).
_DEFAULT_ANTHROPIC_MODEL = "claude-haiku-4-5-20251001"
_FALLBACK_MODELS = (
    "claude-haiku-4-5-20251001",
    "claude-sonnet-4-5-20250929",
    "claude-haiku-4-5",
    "claude-sonnet-4-5",
)


def _model_candidates(primary: str) -> list[str]:
    ordered = [primary, *_FALLBACK_MODELS]
    unique: list[str] = []
    for name in ordered:
        if name and name not in unique:
            unique.append(name)
    return unique


def _is_missing_model(exc: Exception) -> bool:
    text = str(exc).lower()
    return "not_found" in text or "not found" in text


def _is_cache_rejected(exc: Exception) -> bool:
    text = str(exc).lower()
    return "cache_control" in text or "prompt cache" in text or "cached tokens" in text


def _usage_int(usage: Any, key: str) -> int | None:
    if usage is None:
        return None
    value = getattr(usage, key, None)
    if value is None and isinstance(usage, dict):
        value = usage.get(key)
    if value is None:
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def _http_status(exc: Exception) -> int | None:
    for attr in ("status_code", "status"):
        value = getattr(exc, attr, None)
        if value is not None:
            try:
                return int(value)
            except (TypeError, ValueError):
                pass
    response = getattr(exc, "response", None)
    if response is not None:
        value = getattr(response, "status_code", None)
        if value is not None:
            try:
                return int(value)
            except (TypeError, ValueError):
                pass
    text = str(exc)
    for code in (429, 500, 502, 503, 504):
        if str(code) in text:
            return code
    return None


def _is_rate_or_server_error(exc: Exception) -> bool:
    status = _http_status(exc)
    if status in {429, 500, 502, 503, 504}:
        return True
    text = str(exc).lower()
    return "rate_limit" in text or "overloaded" in text or "timeout" in text


def _retry_backoff_s(attempt: int) -> float:
    # 0.5, 1, 2… acotado a 8s
    return min(8.0, 0.5 * (2 ** max(0, attempt)))


def _exc_label(exc: Exception) -> str:
    name = type(exc).__name__
    msg = str(exc).strip().replace("\n", " ")
    if len(msg) > 160:
        msg = msg[:157] + "..."
    return f"{name}: {msg}" if msg else name
