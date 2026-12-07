"""S6 LlmClient: Google Gemini (API externa alternativa a Anthropic)."""

from __future__ import annotations

import logging
import threading
import time
from typing import Any, Iterator

from prototipo.adapters.anthropic.llm import packed_to_anthropic
from prototipo.core.context import LlmResult, PackedPrompt
from prototipo.core.identity import text_stream_chunks
from prototipo.secrets import gemini_api_key, gemini_max_tokens, gemini_model

_LOG = logging.getLogger(__name__)


class GeminiClient:
    name = "gemini"
    accepts_embeddings = False

    def __init__(
        self,
        model: str | None = None,
        *,
        max_tokens: int | None = None,
        temperature: float = 0.3,
    ):
        self.model = model or gemini_model()
        self.name = "gemini"
        self.max_tokens = (
            int(max_tokens) if max_tokens is not None else gemini_max_tokens()
        )
        self.temperature = temperature
        self._lock = threading.Lock()
        self._client = None
        self.last_stream_result: LlmResult | None = None

    def complete(self, prompt: PackedPrompt) -> LlmResult:
        api_key = gemini_api_key()
        if not api_key:
            raise RuntimeError("GEMINI_API_KEY / GOOGLE_API_KEY no está configurada.")
        t0 = time.perf_counter()
        text, usage = self._generate(prompt, api_key)
        latency_ms = max(0, int((time.perf_counter() - t0) * 1000))
        out = (text or "").strip()
        if not out:
            raise RuntimeError("Gemini devolvió respuesta vacía.")
        tokens_out = None
        tokens_in = None
        if usage:
            tokens_in = usage.get("prompt_tokens")
            tokens_out = usage.get("completion_tokens")
        if tokens_out is None:
            tokens_out = max(1, len(out) // 4)
        return LlmResult(
            text=out,
            tokens_in=tokens_in,
            tokens_out=tokens_out,
            latency_ms=latency_ms,
            model=self.model,
            provider="gemini",
            extras={"llm_provider": "gemini"},
        )

    def stream(self, prompt: PackedPrompt) -> Iterator[str]:
        # SDK stream opcional; complete + chunking mantiene el contrato SSE.
        result = self.complete(prompt)
        self.last_stream_result = result
        yield from text_stream_chunks(result.text or "")

    def _http_client(self, api_key: str):
        with self._lock:
            if self._client is None:
                try:
                    from google import genai
                except ImportError as exc:
                    raise RuntimeError(
                        "Falta el paquete google-genai. "
                        "Instalá: pip install google-genai"
                    ) from exc
                self._client = genai.Client(api_key=api_key)
            return self._client

    def _generate(
        self, prompt: PackedPrompt, api_key: str
    ) -> tuple[str, dict[str, int] | None]:
        from google.genai import types

        system, conv = packed_to_anthropic(prompt)
        contents: list[Any] = []
        for row in conv:
            role = "user" if row.get("role") == "user" else "model"
            contents.append(
                types.Content(
                    role=role,
                    parts=[types.Part.from_text(text=str(row.get("content") or ""))],
                )
            )
        if not contents:
            contents = [
                types.Content(
                    role="user", parts=[types.Part.from_text(text=".")]
                )
            ]

        config_kwargs: dict[str, Any] = {
            "temperature": float(self.temperature),
            "max_output_tokens": int(self.max_tokens),
        }
        if system and str(system).strip():
            config_kwargs["system_instruction"] = str(system)

        client = self._http_client(api_key)
        models = _model_candidates(self.model)
        last_error: Exception | None = None
        for model in models:
            try:
                response = client.models.generate_content(
                    model=model,
                    contents=contents,
                    config=types.GenerateContentConfig(**config_kwargs),
                )
                self.model = model
                text = _response_text(response)
                usage = _usage_dict(response)
                return text, usage
            except Exception as exc:
                last_error = exc
                _LOG.warning("Gemini model=%s falló: %s", model, type(exc).__name__)
                continue
        assert last_error is not None
        raise last_error


def _normalize_model_id(name: str) -> str:
    text = (name or "").strip()
    if text.startswith("models/"):
        text = text[len("models/") :]
    return text


def _model_candidates(primary: str) -> list[str]:
    # Nombres vivos en Google AI (listModels); sin prefijo "models/".
    fallbacks = (
        "gemini-3.5-flash-lite",
        "gemini-3.1-flash-lite",
        "gemini-2.5-flash-lite",
        "gemini-2.5-flash",
        "gemini-3.5-flash",
        "gemini-2.5-pro",
    )
    ordered = [_normalize_model_id(primary), *fallbacks]
    unique: list[str] = []
    for name in ordered:
        if name and name not in unique:
            unique.append(name)
    return unique


def _response_text(response: Any) -> str:
    text = getattr(response, "text", None)
    if isinstance(text, str) and text.strip():
        return text.strip()
    parts: list[str] = []
    for cand in getattr(response, "candidates", None) or []:
        content = getattr(cand, "content", None)
        for part in getattr(content, "parts", None) or []:
            t = getattr(part, "text", None)
            if t:
                parts.append(str(t))
    return "\n".join(parts).strip()


def _usage_dict(response: Any) -> dict[str, int] | None:
    meta = getattr(response, "usage_metadata", None)
    if meta is None:
        return None
    prompt = getattr(meta, "prompt_token_count", None)
    out = getattr(meta, "candidates_token_count", None)
    if prompt is None and out is None:
        return None
    data: dict[str, int] = {}
    if prompt is not None:
        try:
            data["prompt_tokens"] = int(prompt)
        except (TypeError, ValueError):
            pass
    if out is not None:
        try:
            data["completion_tokens"] = int(out)
        except (TypeError, ValueError):
            pass
    return data or None
