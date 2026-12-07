"""Gemini S6: secrets + cascade / balance sin llamar a la API real."""

from __future__ import annotations

from prototipo.core.context import ChatTurn, LlmResult, PackedPrompt
from prototipo.http.llm import (
    LoadAwareExternalLlmClient,
    ResilientLlmClient,
    _build_live_llm_chain,
    reset_runtime_llm_for_tests,
)
from prototipo.secrets import gemini_api_key, gemini_model, llm_provider_preference


def test_gemini_model_default(monkeypatch):
    from prototipo import secrets as sec

    monkeypatch.setattr(sec, "_LOADED", True)
    monkeypatch.delenv("GEMINI_MODEL", raising=False)
    assert gemini_model() == "gemini-3.5-flash-lite"


def test_gemini_api_key_aliases(monkeypatch):
    from prototipo import secrets as sec

    monkeypatch.setattr(sec, "_LOADED", True)
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.delenv("GOOGLE_API_KEY", raising=False)
    monkeypatch.delenv("GOOGLE_GENAI_API_KEY", raising=False)
    assert gemini_api_key() is None
    monkeypatch.setenv("GOOGLE_API_KEY", "test-google-key")
    assert gemini_api_key() == "test-google-key"


def test_provider_preference(monkeypatch):
    from prototipo import secrets as sec

    monkeypatch.setattr(sec, "_LOADED", True)
    monkeypatch.delenv("TESIS_LLM_PROVIDER", raising=False)
    assert llm_provider_preference() == "auto"
    monkeypatch.setenv("TESIS_LLM_PROVIDER", "gemini")
    assert llm_provider_preference() == "gemini"


def test_cascade_prefers_gemini_when_requested(monkeypatch):
    from prototipo import secrets as sec
    from prototipo.http import llm as llm_mod

    monkeypatch.setattr(sec, "_LOADED", True)
    monkeypatch.setenv("TESIS_DISABLE_LIVE_LLM", "0")
    monkeypatch.setenv("TESIS_LLM_PROVIDER", "gemini")
    monkeypatch.setenv("GEMINI_API_KEY", "fake-gemini")
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.setattr(llm_mod, "live_llm_blocked", lambda: False)
    monkeypatch.setattr(llm_mod, "live_llm_enabled", lambda: True)
    reset_runtime_llm_for_tests()

    class _FakeGemini:
        name = "gemini"

        def complete(self, prompt):
            return LlmResult(text="hola gemini", model="gemini-3.5-flash-lite", provider="gemini")

    monkeypatch.setattr(
        "prototipo.adapters.gemini.llm.GeminiClient",
        lambda *a, **k: _FakeGemini(),
    )
    chain = _build_live_llm_chain()
    assert isinstance(chain, ResilientLlmClient)
    assert getattr(chain.primary, "name", "") == "gemini"
    prompt = PackedPrompt(
        messages=[ChatTurn(role="user", content="¿trámites DNI?")],
        method_id="identity",
    )
    out = chain.complete(prompt)
    assert "gemini" in (out.text or "").lower()


def test_runtime_chain_uses_gemini_only_even_with_anthropic_key(monkeypatch):
    """Anthropic quedó fuera: con ambas claves solo se instancia Gemini."""
    from prototipo import secrets as sec
    from prototipo.http import llm as llm_mod

    monkeypatch.setattr(sec, "_LOADED", True)
    monkeypatch.setenv("TESIS_LLM_PROVIDER", "auto")
    monkeypatch.setenv("GEMINI_API_KEY", "fake-gemini")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "fake-anthropic")
    monkeypatch.setattr(llm_mod, "live_llm_blocked", lambda: False)
    monkeypatch.setattr(llm_mod, "live_llm_enabled", lambda: True)
    reset_runtime_llm_for_tests()

    calls: list[str] = []

    class _Fake:
        def __init__(self, name: str):
            self.name = name

        def complete(self, prompt):
            calls.append(self.name)
            return LlmResult(text=f"ok {self.name}", model=self.name, provider=self.name)

    monkeypatch.setattr(
        "prototipo.adapters.gemini.llm.GeminiClient",
        lambda *a, **k: _Fake("gemini"),
    )

    def _boom(*_a, **_k):
        raise AssertionError("AnthropicClaudeClient no debe instanciarse")

    monkeypatch.setattr(
        "prototipo.adapters.anthropic.llm.AnthropicClaudeClient",
        _boom,
    )

    chain = _build_live_llm_chain()
    assert isinstance(chain, ResilientLlmClient)
    assert getattr(chain.primary, "name", "") == "gemini"

    prompt = PackedPrompt(
        messages=[ChatTurn(role="user", content="hola")],
        method_id="identity",
    )
    out = chain.complete(prompt)
    assert calls == ["gemini"]
    assert "gemini" in (out.text or "")


def test_env_example_documents_gemini():
    from pathlib import Path

    text = Path(__file__).resolve().parents[1].joinpath(".env.example").read_text(
        encoding="utf-8"
    )
    assert "GEMINI_API_KEY=" in text
    assert "GEMINI_MODEL=" in text
    assert "TESIS_LLM_PROVIDER=" in text
    assert "TESIS_LLM_BALANCE_RATIO=" in text
    assert "AQ." not in text
