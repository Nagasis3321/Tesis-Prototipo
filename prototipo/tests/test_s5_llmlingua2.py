"""LLMLingua-2: offline (proxy), auto→offline en CI, library skippeable."""

from unittest.mock import MagicMock, patch

import pytest

from prototipo.compression.catalog import MethodCatalog
from prototipo.compression.offline.text import count_tokens, joined_text
from prototipo.compression.contract import (
    BACKEND_LIBRARY,
    BACKEND_OFFLINE,
    FAMILY_PROMPT,
    META_BACKEND,
    META_EXTRACTIVE,
    META_FAMILY,
    META_METHOD,
    META_UNIT,
    UNIT_TOKEN,
    TechniqueInput,
)
from prototipo.compression.decorator import TechniqueDecorator, identity_chain
from prototipo.compression.modules.llmlingua2.engine import (
    BACKEND_AUTO,
    LLMLingua2Engine,
    drop_tokens_to_budget,
    llmlingua_lib_available,
    resolve_backend,
)
from prototipo.compression.state import CompressionState, as_candidates, as_user_message
from prototipo.core.context import Chunk, UserMessage


pytest.importorskip("yaml")


@pytest.fixture(autouse=True)
def _reset_llmlingua2_compressor():
    from prototipo.adapters.llmlingua.reducer import reset_prompt_compressor_cache

    reset_prompt_compressor_cache()
    yield
    reset_prompt_compressor_cache()


DNI = (
    "Inscripción de DNI en RENAPER. "
    "El horario de atención es de lunes a viernes de 8 a 14. "
    "La sede de Posadas queda en calle Sarmiento 123. "
    "Debe llevar DNI anterior, partida de nacimiento y foto 4x4. "
) * 6

TAX = (
    "El impuesto inmobiliario municipal se paga en rentas. "
    "La tasa se vence el día 10 de cada mes. "
    "No corresponde al registro nacional de las personas. "
) * 6

FAQ = (
    "Preguntas frecuentes del portal ciudadano. "
    "Cómo crear un usuario y recuperar la contraseña. "
    "Términos y condiciones del sitio web institucional. "
) * 6

CANDIDATES = [
    {"id": "tax", "text": TAX},
    {"id": "dni", "text": DNI},
    {"id": "faq", "text": FAQ},
]

QUESTION = "¿cuándo inscribo el DNI y cuál es el horario de RENAPER?"

ORIGIN = "\n\n".join(c["text"] for c in CANDIDATES)

HAS_LLMLINGUA = llmlingua_lib_available()


def _chunks() -> list[Chunk]:
    return [Chunk(id=c["id"], text=c["text"]) for c in CANDIDATES]


def _apply(chunks=None, params=None, query=None, method_id: str = "llmlingua2"):
    inp = TechniqueInput.from_call(
        method_id,
        list(chunks if chunks is not None else _chunks()),
        params if params is not None else {"target_tokens": 30, "backend": "offline"},
        query if query is not None else UserMessage(text=QUESTION),
    )
    return LLMLingua2Engine().apply(inp)


def _run_catalog(**params):
    catalog = MethodCatalog.from_file()
    technique = catalog.build("llmlingua2")
    state = CompressionState(
        user_message=as_user_message(QUESTION),
        candidates=as_candidates(CANDIDATES),
        sequence_name="llmlingua2",
    )
    return TechniqueDecorator(identity_chain, technique, params)(state)


def test_offline_target_tokens_30_is_shorter_than_origin():
    state = _run_catalog(target_tokens=30, backend="offline", task_agnostic=False)
    out = joined_text(state.candidates.chunks)
    assert count_tokens(out) < count_tokens(ORIGIN)
    assert count_tokens(out) <= 36


def test_offline_warning_mentions_offline_and_gap():
    state = _run_catalog(target_tokens=30, backend="offline")
    assert any("offline" in w for w in state.warnings)
    assert any("GAP" in w or "PromptCompressor" in w for w in state.warnings)


def test_single_compressed_chunk_keeps_source_ids():
    out = _apply()
    assert len(out.chunks) == 1
    chunk = out.chunks[0]
    assert chunk.id == "compressed"
    assert chunk.metadata["source_ids"] == ["tax", "dni", "faq"]


def test_stamps_prompt_token_extractive_metadata():
    out = _apply()
    meta = out.chunks[0].metadata
    assert meta[META_FAMILY] == FAMILY_PROMPT
    assert meta[META_UNIT] == UNIT_TOKEN
    assert meta[META_EXTRACTIVE] is True
    assert meta[META_METHOD] == "llmlingua2"
    assert meta[META_BACKEND] == BACKEND_OFFLINE
    assert out.extras["backend"] == BACKEND_OFFLINE
    assert out.extras["target_tokens"] == 30


def test_keeps_query_terms_when_not_task_agnostic():
    out = _apply(params={"target_tokens": 30, "backend": "offline", "task_agnostic": False})
    text = out.chunks[0].text
    lowered = text.lower()
    assert "dni" in lowered or "renaper" in lowered or "horario" in lowered
    origin_tokens = {w for w in ORIGIN.replace(".", " ").split() if w}
    for token in text.split():
        assert token in origin_tokens or token.lower() in ORIGIN.lower()


def test_offline_task_agnostic_is_still_extractive():
    out = _apply(params={"target_tokens": 30, "backend": "offline", "task_agnostic": True})
    text = out.chunks[0].text
    assert count_tokens(text) <= 36
    for token in text.split():
        assert token.lower() in ORIGIN.lower() or token in ORIGIN


def test_does_not_mutate_input_chunks():
    original = _chunks()
    snapshot = [(c.id, c.text, dict(c.metadata)) for c in original]
    _apply(original)
    assert [(c.id, c.text, dict(c.metadata)) for c in original] == snapshot


def test_drop_tokens_to_budget_is_extractive_and_under_budget():
    compressed = drop_tokens_to_budget(ORIGIN, QUESTION, 30)
    assert count_tokens(compressed) <= 36
    assert count_tokens(compressed) < count_tokens(ORIGIN)
    assert "DNI" in compressed or "RENAPER" in compressed or "horario" in compressed.lower()


def test_already_under_budget_keeps_original_surface():
    chunks = [Chunk(id="a", text="Horario RENAPER de 8 a 14.")]
    out = _apply(chunks, params={"target_tokens": 400, "backend": "offline"})
    assert out.chunks[0].text == "Horario RENAPER de 8 a 14."
    assert out.extras["tokens_in"] == out.extras["tokens_out"]


def test_default_backend_is_auto():
    catalog = MethodCatalog.from_file()
    technique = catalog.build("llmlingua2")
    assert technique.requires_query is True
    assert technique.default_params["backend"] == BACKEND_AUTO
    assert technique.default_params["target_tokens"] == 550
    assert technique.default_params.get("task_agnostic") is True


def test_resolve_backend_auto_falls_back_without_lib(monkeypatch):
    if not HAS_LLMLINGUA:
        assert resolve_backend("auto") == BACKEND_OFFLINE
        assert resolve_backend("library") == BACKEND_OFFLINE
    else:
        # Sin permiso de descarga ni pesos: auto → offline (no colgar HF).
        monkeypatch.delenv("S5_ALLOW_MODEL_DOWNLOAD", raising=False)
        monkeypatch.setattr(
            "prototipo.compression.modules.llmlingua2.engine._llmlingua2_weights_cached",
            lambda model_name=None: False,
        )
        assert resolve_backend("auto") == BACKEND_OFFLINE
        assert resolve_backend("library") == BACKEND_LIBRARY
        monkeypatch.setenv("S5_ALLOW_MODEL_DOWNLOAD", "1")
        assert resolve_backend("auto") == BACKEND_LIBRARY
    assert resolve_backend("offline") == BACKEND_OFFLINE


def test_auto_without_llmlingua_uses_offline_proxy():
    if HAS_LLMLINGUA:
        pytest.skip("llmlingua instalado; auto iría a library")
    out = _apply(params={"target_tokens": 30, "backend": "auto"})
    assert out.extras["backend"] == BACKEND_OFFLINE
    assert out.extras["backend_requested"] == BACKEND_AUTO
    assert any("auto→offline" in w for w in out.warnings)


def test_library_backend_falls_back_offline_without_package():
    if HAS_LLMLINGUA:
        pytest.skip("llmlingua instalado; no forzamos fallback offline")
    out = _apply(params={"target_tokens": 30, "backend": "library"})
    assert out.extras["backend"] == BACKEND_OFFLINE


@pytest.mark.skipif(not HAS_LLMLINGUA, reason="llmlingua no instalado")
def test_library_backend_calls_promptcompressor_llmlingua2():
    """Con lib instalada: verifica use_llmlingua2=True (no descarga si se mockea)."""
    fake_out = {
        "compressed_prompt": "DNI RENAPER horario 8 14",
        "compressed_tokens": 6,
        "origin_tokens": 100,
    }
    fake_compressor = MagicMock()
    fake_compressor.compress_prompt.return_value = fake_out

    with patch(
        "llmlingua.PromptCompressor", return_value=fake_compressor
    ) as ctor:
        out = _apply(
            params={
                "target_tokens": 30,
                "backend": "library",
                "force_context_ids": [1],
                "task_agnostic": True,
            }
        )

    ctor.assert_called()
    kwargs = ctor.call_args.kwargs
    assert kwargs.get("use_llmlingua2") is True
    call_kw = fake_compressor.compress_prompt.call_args.kwargs
    assert call_kw.get("question") == ""
    assert call_kw.get("force_context_ids") == [1]
    assert out.extras["backend"] == BACKEND_LIBRARY
    assert out.extras["use_llmlingua2"] is True
    assert out.chunks[0].text == "DNI RENAPER horario 8 14"
    assert out.chunks[0].metadata[META_BACKEND] == BACKEND_LIBRARY
    assert out.chunks[0].metadata["task_agnostic"] is True


def test_library_path_mocked_without_install():
    """Verifica cableado paper-faithful aunque llmlingua no esté en el venv."""
    if HAS_LLMLINGUA:
        pytest.skip("cubierto por test_library_backend_calls_promptcompressor_llmlingua2")

    fake_out = {
        "compressed_prompt": "sede Posadas Sarmiento",
        "compressed_tokens": 4,
        "origin_tokens": 80,
    }
    fake_compressor = MagicMock()
    fake_compressor.compress_prompt.return_value = fake_out
    fake_mod = MagicMock()
    fake_mod.PromptCompressor = MagicMock(return_value=fake_compressor)

    with patch.dict("sys.modules", {"llmlingua": fake_mod}), patch(
        "prototipo.compression.modules.llmlingua2.engine.llmlingua_lib_available",
        return_value=True,
    ):
        out = _apply(
            params={
                "target_tokens": 40,
                "backend": "library",
                "force_context_ids": "0,2",
            }
        )

    fake_mod.PromptCompressor.assert_called()
    ctor_kw = fake_mod.PromptCompressor.call_args.kwargs
    assert ctor_kw.get("use_llmlingua2") is True
    call_kw = fake_compressor.compress_prompt.call_args.kwargs
    assert call_kw.get("question") == ""
    assert call_kw.get("instruction") == ""
    assert call_kw.get("force_context_ids") == [0, 2]
    assert call_kw.get("target_token") == 40
    assert out.extras["backend"] == BACKEND_LIBRARY
    assert out.chunks[0].id == "compressed"
    assert "Posadas" in out.chunks[0].text


def test_compare_example_identity_truncate_llmlingua2():
    """Ejemplo de invocación tipo compare C7 (solo llmlingua2 aquí)."""
    catalog = MethodCatalog.from_file()
    technique = catalog.build("llmlingua2")
    state = _run_catalog(target_tokens=30, backend="offline", task_agnostic=False)
    assert len(state.candidates.chunks) == 1
    assert state.candidates.chunks[0].id == "compressed"
    assert technique.default_params["backend"] == "auto"


def test_prompt_compressor_is_cached_across_reduces():
    from prototipo.adapters.llmlingua.reducer import (
        LLMLingua2Reducer,
        get_prompt_compressor,
        reset_prompt_compressor_cache,
    )
    from prototipo.core.context import CandidateSet
    from prototipo.core.identity import ApproxTokenCounter

    reset_prompt_compressor_cache()
    fake_out = {
        "compressed_prompt": "DNI 8 a 14",
        "compressed_tokens": 4,
        "origin_tokens": 20,
    }
    fake_compressor = MagicMock()
    fake_compressor.compress_prompt.return_value = fake_out
    candidates = CandidateSet(chunks=[Chunk(id="c1", text=DNI)])
    fake_mod = MagicMock()
    fake_mod.PromptCompressor = MagicMock(return_value=fake_compressor)

    with patch.dict("sys.modules", {"llmlingua": fake_mod}):
        reducer = LLMLingua2Reducer(target_tokens=30)
        reducer.reduce(candidates, None, 30, ApproxTokenCounter())
        reducer.reduce(candidates, None, 30, ApproxTokenCounter())
        get_prompt_compressor()

    assert fake_mod.PromptCompressor.call_count == 1


def test_library_timeout_default_is_at_least_90s(monkeypatch):
    from prototipo.compression.modules.llmlingua2.engine import _library_timeout_s

    monkeypatch.delenv("TESIS_LLMLINGUA2_LIBRARY_TIMEOUT_S", raising=False)
    assert _library_timeout_s() == 90.0
    monkeypatch.setenv("TESIS_LLMLINGUA2_LIBRARY_TIMEOUT_S", "12")
    assert _library_timeout_s() == 12.0
    monkeypatch.setenv("TESIS_LLMLINGUA2_LIBRARY_TIMEOUT_S", "5")
    assert _library_timeout_s() == 12.0


def test_reducer_no_expansion_guard_skips_prompt_compressor():
    from prototipo.adapters.llmlingua.reducer import (
        LLMLingua2Reducer,
        reset_prompt_compressor_cache,
    )
    from prototipo.core.context import CandidateSet
    from prototipo.core.identity import ApproxTokenCounter

    reset_prompt_compressor_cache()
    fake_compressor = MagicMock()
    fake_mod = MagicMock()
    fake_mod.PromptCompressor = MagicMock(return_value=fake_compressor)
    text = "Costo del DNI: $7.500. Horario de atención: lunes a viernes de 8 a 14."
    candidates = CandidateSet(chunks=[Chunk(id="c1", text=text)])
    counter = ApproxTokenCounter()
    expected_tokens = counter.count(text)

    with patch.dict("sys.modules", {"llmlingua": fake_mod}):
        reducer = LLMLingua2Reducer(target_tokens=550)
        res = reducer.reduce(candidates, None, 550, counter)

    assert res.text == text
    assert res.tokens_in == expected_tokens
    assert res.tokens_out == expected_tokens
    assert res.ratio == 1.0
    assert res.latency_ms == 0
    assert any("no_compression_needed" in w for w in res.warnings)
    assert fake_mod.PromptCompressor.call_count == 0
    assert fake_compressor.compress_prompt.call_count == 0
