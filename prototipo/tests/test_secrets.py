"""Secretos locales: tests no llaman a Claude ni imprimen la clave."""

from prototipo.core.identity import EchoLlmClient
from prototipo.http.llm import resolve_runtime_llm
from prototipo.secrets import live_llm_enabled


def test_live_llm_is_disabled_under_pytest():
    assert live_llm_enabled() is False
    assert isinstance(resolve_runtime_llm(), EchoLlmClient)


def test_env_example_has_placeholder_not_a_key():
    from pathlib import Path

    text = Path(__file__).resolve().parents[1].joinpath(".env.example").read_text(
        encoding="utf-8"
    )
    assert "ANTHROPIC_API_KEY=" in text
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
