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

        client = self._http_client(api_key)
        models = _model_candidates(self.model)
        cache = anthropic_prompt_cache()
        last_error: Exception | None = None
        t0 = time.perf_counter()
        response = None
        used_model = self.model
        # #region agent log
        _agent_debug_log(
            "A",
            "adapters/anthropic/llm.py:complete",
            "model_candidates",
            {"primary": self.model, "candidates": models},
        )
        # #endregion
        for model in models:
            try:
                response = self._create_message(client, model, prompt, cache=cache)
                used_model = model
                self.model = model
                # #region agent log
                _agent_debug_log(
                    "A",
                    "adapters/anthropic/llm.py:complete",
                    "model_ok",
                    {"model": model},
                )
                # #endregion
                break
            except Exception as exc:
                last_error = exc
                # #region agent log
                _agent_debug_log(
                    "A",
                    "adapters/anthropic/llm.py:complete",
                    "model_fail",
                    {
                        "model": model,
                        "exc": type(exc).__name__,
                        "msg": str(exc)[:200],
                        "missing": _is_missing_model(exc),
                    },
                )
                # #endregion
                if cache and _is_cache_rejected(exc):
                    _LOG.info("Claude rechazó prompt cache; se reintenta sin cache")
                    cache = False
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
                if not _is_missing_model(exc):
                    raise
        if response is None:
            raise last_error or RuntimeError("Claude no devolvió una respuesta.")
        latency_ms = int((time.perf_counter() - t0) * 1000)
        from prototipo.generation.answer_format import sanitize_citizen_answer

        text = sanitize_citizen_answer(_content_text(response))
        usage = getattr(response, "usage", None)
        tokens_in = getattr(usage, "input_tokens", None) if usage else None
        tokens_out = getattr(usage, "output_tokens", None) if usage else None
        return LlmResult(
            text=text,
            tokens_in=tokens_in,
            tokens_out=tokens_out,
            latency_ms=latency_ms,
            model=used_model,
            provider="anthropic",
        )

    def _create_message(
        self,
        client: Any,
        model: str,
        prompt: PackedPrompt,
        *,
        cache: bool,
    ):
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
        return client.messages.create(**kwargs)

    def _http_client(self, api_key: str):
        from anthropic import Anthropic

        with self._lock:
            if self._client is None:
                http_client = _shared_http_client()
                kwargs: dict[str, Any] = {
                    "api_key": api_key,
                    "max_retries": 1,
                    "timeout": 45.0,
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
                kwargs["limits"] = limits_cls(
                    max_connections=8,
                    max_keepalive_connections=8,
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


def _agent_debug_log(
    hypothesis_id: str, location: str, message: str, data: dict[str, Any]
) -> None:
    # #region agent log
    try:
        import json
        import pathlib
        import urllib.request

        payload = {
            "sessionId": "0cd35a",
            "runId": "post-fix",
            "hypothesisId": hypothesis_id,
            "location": location,
            "message": message,
            "data": data,
            "timestamp": int(time.time() * 1000),
        }
        line = json.dumps(payload, ensure_ascii=False) + "\n"
        path = pathlib.Path("/app/prototipo/debug-0cd35a.log")
        try:
            with path.open("a", encoding="utf-8") as fh:
                fh.write(line)
        except Exception:
            pass
        body = line.encode("utf-8")
        for url in (
            "http://host.docker.internal:7384/ingest/4562f0ed-9bd1-4152-b378-ccb078651fec",
            "http://172.17.0.1:7384/ingest/4562f0ed-9bd1-4152-b378-ccb078651fec",
        ):
            try:
                req = urllib.request.Request(
                    url,
                    data=body,
                    headers={
                        "Content-Type": "application/json",
                        "X-Debug-Session-Id": "0cd35a",
                    },
                    method="POST",
                )
                urllib.request.urlopen(req, timeout=1).read()
                break
            except Exception:
                continue
    except Exception:
        pass
    # #endregion


def _is_missing_model(exc: Exception) -> bool:
    text = str(exc).lower()
    return "not_found" in text or "not found" in text


def _is_cache_rejected(exc: Exception) -> bool:
    text = str(exc).lower()
    return "cache_control" in text or "prompt cache" in text or "cached tokens" in text
