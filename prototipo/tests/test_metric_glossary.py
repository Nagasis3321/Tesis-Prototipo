"""El glosario METRICAS.md define cada clave que se persiste."""

from pathlib import Path

from prototipo.evaluation.metric_catalog import GLOSSARY_PATH, keys_required_in_glossary

ROOT = Path(__file__).resolve().parents[2]


def test_glossary_defines_every_registered_metric_key():
    text = (ROOT / GLOSSARY_PATH).read_text(encoding="utf-8")
    missing = [key for key in keys_required_in_glossary() if f"`{key}`" not in text]
    assert not missing, f"Faltan definiciones canónicas en {GLOSSARY_PATH}: {missing}"


def test_glossary_states_tokens_out_homonym():
    text = (ROOT / GLOSSARY_PATH).read_text(encoding="utf-8")
    assert "completion" in text.lower()
    assert "contexto" in text.lower()
    assert "tiktoken" in text.lower()
    assert "homónimo" in text.lower() or "homonimo" in text.lower()
