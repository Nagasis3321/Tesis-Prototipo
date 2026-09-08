"""S6 LlmClient: Anthropic Claude. No se monta en POST /answer/ de ElMisio."""

from __future__ import annotations

import threading
import time
from typing import Any

from prototipo.core.context import LlmResult, PackedPrompt
from prototipo.secrets import anthropic_api_key, anthropic_model


def packed_to_anthropic(prompt: PackedPrompt) -> tuple[str, list[dict[str, str]]]:
    """Separa system (plantilla + contexto) del hilo user/assistant."""
    system = "\n\n".join(
        turn.content for turn in prompt.messages if turn.role == "system" and turn.content
    )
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


class AnthropicClaudeClient:
    name = "claude"
    accepts_embeddings = False

    def __init__(
        self,
        model: str | None = None,
        *,
        max_tokens: int = 2048,
        temperature: float = 0.3,
    ):
        self.model = model or anthropic_model()
        self.max_tokens = max_tokens
        self.temperature = temperature
        self._lock = threading.Lock()
        self._client = None

    def complete(self, prompt: PackedPrompt) -> LlmResult:
        api_key = anthropic_api_key()
        if not api_key:
            raise RuntimeError("ANTHROPIC_API_KEY no está configurada.")
        try:
            from anthropic import Anthropic
        except ImportError as exc:
            raise RuntimeError(
                "Falta el paquete anthropic. Instalá: pip install anthropic"
            ) from exc

        system, messages = packed_to_anthropic(prompt)
        client = self._http_client(api_key)
        models = _model_candidates(self.model)
        last_error: Exception | None = None
        t0 = time.perf_counter()
        response = None
        used_model = self.model
        for model in models:
            try:
                kwargs: dict[str, Any] = {
                    "model": model,
                    "max_tokens": self.max_tokens,
                    "messages": messages,
                }
                if system:
                    kwargs["system"] = system
                if self.temperature is not None:
                    kwargs["extra_body"] = {"temperature": self.temperature}
                response = client.messages.create(**kwargs)
                used_model = model
                self.model = model
                break
            except Exception as exc:
                last_error = exc
                if not _is_missing_model(exc):
                    raise
        if response is None:
            raise last_error or RuntimeError("Claude no devolvió una respuesta.")
        latency_ms = int((time.perf_counter() - t0) * 1000)
        text = _content_text(response)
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

    def _http_client(self, api_key: str):
        from anthropic import Anthropic

        with self._lock:
            if self._client is None:
                self._client = Anthropic(api_key=api_key)
            return self._client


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


def _model_candidates(primary: str) -> list[str]:
    ordered = [
        primary,
        "claude-sonnet-4-20250514",
        "claude-sonnet-4-5-20250929",
        "claude-3-5-sonnet-20241022",
    ]
    unique: list[str] = []
    for name in ordered:
        if name and name not in unique:
            unique.append(name)
    return unique


def _is_missing_model(exc: Exception) -> bool:
    text = str(exc).lower()
    return "not_found" in text or "not found" in text
