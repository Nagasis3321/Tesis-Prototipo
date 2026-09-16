"""Secretos locales: tests no llaman a Claude ni imprimen la clave."""

from prototipo.core.identity import EchoLlmClient
from prototipo.http.llm import resolve_runtime_llm
from prototipo.secrets import anthropic_max_tokens, anthropic_model, anthropic_prompt_cache, live_llm_enabled


def test_live_llm_is_disabled_under_pytest():
    assert live_llm_enabled() is False
    assert isinstance(resolve_runtime_llm(), EchoLlmClient)


def test_anthropic_model_defaults_to_haiku(monkeypatch):
    from prototipo import secrets as sec

    monkeypatch.setattr(sec, "_LOADED", True)
    monkeypatch.delenv("ANTHROPIC_MODEL", raising=False)
    assert anthropic_model() == "claude-haiku-4-5-20251001"


def test_anthropic_max_tokens_default_and_clamp(monkeypatch):
    from prototipo import secrets as sec

    monkeypatch.setattr(sec, "_LOADED", True)
    monkeypatch.delenv("ANTHROPIC_MAX_TOKENS", raising=False)
    assert anthropic_max_tokens() == 512
    monkeypatch.setenv("ANTHROPIC_MAX_TOKENS", "256")
    assert anthropic_max_tokens() == 256
    monkeypatch.setenv("ANTHROPIC_MAX_TOKENS", "99999")
    assert anthropic_max_tokens() == 4096
    monkeypatch.setenv("ANTHROPIC_PROMPT_CACHE", "0")
    assert anthropic_prompt_cache() is False
    monkeypatch.delenv("ANTHROPIC_PROMPT_CACHE", raising=False)
    assert anthropic_prompt_cache() is True


def test_env_example_has_placeholder_not_a_key():
    from pathlib import Path

    text = Path(__file__).resolve().parents[1].joinpath(".env.example").read_text(
        encoding="utf-8"
    )
    assert "ANTHROPIC_MODEL=claude-haiku-4-5-20251001" in text
    assert "ANTHROPIC_API_KEY=" in text
    assert "ANTHROPIC_MAX_TOKENS=" in text
    assert "ANTHROPIC_PROMPT_CACHE=" in text
    assert "sk-ant-" not in text


def test_empty_env_var_is_filled_from_dotenv(tmp_path, monkeypatch):
    from prototipo import secrets as sec

    env_file = tmp_path / ".env"
    env_file.write_text("ANTHROPIC_API_KEY=test-key-from-file\n", encoding="utf-8")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "")
    monkeypatch.setattr(sec, "_ENV_FILES", (env_file,))
    monkeypatch.setattr(sec, "_LOADED", False)
    sec.load_secrets(force=True)
    assert sec.anthropic_api_key() == "test-key-from-file"

    from pathlib import Path

    text = Path(__file__).resolve().parents[1].joinpath(".gitignore").read_text(
        encoding="utf-8"
    )
    assert ".env" in text
