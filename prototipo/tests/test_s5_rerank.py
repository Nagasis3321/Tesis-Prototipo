"""Rerank: reordena y recorta cantidad de chunks.

`backend=offline` = overlap léxico (CI).
`backend=library` = CrossEncoder si hay sentence-transformers+pesos; si no, fallback offline.
"""

import importlib.util
from unittest.mock import MagicMock, patch

from prototipo.compression.catalog import MethodCatalog
from prototipo.compression.contract import (
    BACKEND_LIBRARY,
    BACKEND_OFFLINE,
    FAMILY_RERANK,
    META_BACKEND,
    META_FAMILY,
    META_UNIT,
    UNIT_CHUNK,
    TechniqueInput,
)
from prototipo.compression.modules.rerank.engine import RerankEngine
from prototipo.core.context import Chunk, UserMessage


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

QUESTION = "¿cuándo inscribo el DNI y cuál es el horario de RENAPER?"


def _chunks() -> list[Chunk]:
    return [
        Chunk(id="tax", text=TAX, metadata={"origen": "rentas"}),
        Chunk(id="dni", text=DNI, metadata={"origen": "renaper"}),
        Chunk(id="faq", text=FAQ, metadata={"origen": "portal"}),
    ]


def _apply(params: dict | None = None, query: str | None = QUESTION) -> object:
    return RerankEngine().apply(
        TechniqueInput.from_call(
            "rerank",
            _chunks(),
            dict(params or {}),
            UserMessage(text=query) if query is not None else None,
        )
    )


def test_top_n_1_keeps_dni_from_tax_dni_faq_fixture():
    out = _apply({"top_n": 1})
    assert [c.id for c in out.chunks] == ["dni"]
    assert "RENAPER" in out.chunks[0].text


def test_writes_rerank_score_and_does_not_cut_chunk_text():
    original = _chunks()
    out = _apply({"top_n": 2})
    assert out.chunks[0].id == "dni"
    assert [c.id for c in out.chunks] == ["dni", "tax"]
    dni = next(c for c in out.chunks if c.id == "dni")
    assert dni.text == DNI
    assert "rerank_score" in dni.metadata
    assert isinstance(dni.metadata["rerank_score"], float)
    assert dni.metadata["rerank_score"] > 0
    assert dni.metadata.get(META_FAMILY) == FAMILY_RERANK
    assert dni.metadata.get(META_UNIT) == UNIT_CHUNK
    assert dni.metadata.get(META_BACKEND) == BACKEND_OFFLINE
    assert original[1].text == DNI
    assert "rerank_score" not in original[1].metadata


def test_top_n_equal_to_k_reorders_without_dropping():
    out = _apply({"top_n": 3})
    assert len(out.chunks) == 3
    assert {c.id for c in out.chunks} == {"tax", "dni", "faq"}
    assert out.chunks[0].id == "dni"
    assert all(c.text in (TAX, DNI, FAQ) for c in out.chunks)
    assert all(c.text == DNI or c.text == TAX or c.text == FAQ for c in out.chunks)


def test_scorer_bow_also_puts_dni_first():
    out = _apply({"top_n": 1, "scorer": "bow"})
    assert [c.id for c in out.chunks] == ["dni"]
    assert out.extras["scorer"] == "bow_cosine"


def test_catalog_requires_query_and_defaults():
    spec = MethodCatalog.from_file().spec("rerank")
    assert spec.requires_query is True
    assert spec.default_params["top_n"] == 7
    assert spec.default_params.get("scorer", "overlap") == "overlap"
    assert spec.default_params.get("backend", "offline") == "offline"
    assert "cross-encoder" in (spec.default_params.get("model") or "")


def test_apply_signature_stays_usable_by_longllmlingua():
    # LongLLMLinguaEngine llama exactamente así el paso coarse. No cambiar la firma.
    out = RerankEngine().apply(
        TechniqueInput.from_call("rerank", _chunks(), {"top_n": 2}, UserMessage(text=QUESTION))
    )
    assert len(out.chunks) == 2
    assert out.chunks[0].id == "dni"


def test_top_n_zero_drops_all_chunks():
    out = _apply({"top_n": 0})
    assert out.chunks == []
    assert out.extras["top_n"] == 0


def test_unknown_scorer_falls_back_to_overlap():
    out = _apply({"top_n": 1, "scorer": "bert"})
    assert out.chunks[0].id == "dni"
    assert out.extras["scorer"] == "overlap_lexical"
    assert any("desconocido" in w for w in out.warnings)


def test_empty_query_keeps_original_order_when_cutting():
    out = _apply({"top_n": 2}, query="")
    assert [c.id for c in out.chunks] == ["tax", "dni"]
    assert any("query vacía" in w for w in out.warnings)


def test_library_backend_falls_back_offline_without_sentence_transformers():
    """Sin sentence-transformers: library → offline + warning; CI no descarga."""
    with patch(
        "prototipo.compression.modules.rerank.library.sentence_transformers_available",
        return_value=False,
    ):
        out = _apply({"top_n": 1, "backend": "library"})
    assert out.chunks[0].id == "dni"
    assert out.extras["backend"] == BACKEND_OFFLINE
    assert out.extras["requested_backend"] == BACKEND_LIBRARY
    assert out.chunks[0].text == DNI  # integridad post-rerank
    assert any("sentence-transformers" in w.lower() or "offline" in w.lower() for w in out.warnings)
    assert any("nogueira2019passage" in w for w in out.warnings)


def test_library_backend_uses_cross_encoder_when_scores_available():
    """Camino paper: scores del CrossEncoder reordenan; texto intacto; s5_backend=library."""
    # Scores artificiales: faq > dni > tax → top_n=2 = faq, dni
    fake_scores = [0.1, 0.5, 0.9]

    with patch(
        "prototipo.compression.modules.rerank.engine.score_pairs_cross_encoder",
        return_value=(fake_scores, None),
    ):
        out = _apply({"top_n": 2, "backend": "library"})

    assert [c.id for c in out.chunks] == ["faq", "dni"]
    assert out.extras["backend"] == BACKEND_LIBRARY
    assert out.extras["scorer"] == "cross_encoder"
    assert out.chunks[0].metadata.get(META_BACKEND) == BACKEND_LIBRARY
    assert out.chunks[0].text == FAQ
    assert out.chunks[1].text == DNI
    assert any("CrossEncoder" in w for w in out.warnings)


def test_library_backend_ce_failure_falls_back_with_warning():
    with patch(
        "prototipo.compression.modules.rerank.engine.score_pairs_cross_encoder",
        return_value=(None, "rerank: no se pudo cargar CrossEncoder 'x'; se usa offline"),
    ):
        out = _apply({"top_n": 1, "backend": "library"})
    assert out.chunks[0].id == "dni"
    assert out.extras["backend"] == BACKEND_OFFLINE
    assert any("CrossEncoder" in w or "offline" in w for w in out.warnings)


def test_text_integrity_after_rerank_top_n_default_seven():
    """Con top_n=7 sobre 3 chunks no se altera el texto de ninguno."""
    originals = {c.id: c.text for c in _chunks()}
    out = _apply({"top_n": 7, "backend": "offline"})
    assert len(out.chunks) == 3
    for chunk in out.chunks:
        assert chunk.text == originals[chunk.id]


def _st_installed() -> bool:
    return importlib.util.find_spec("sentence_transformers") is not None


def test_cross_encoder_predict_path_mocked_model():
    """Cubre library.py: predict sobre pares mockeados."""
    from prototipo.compression.modules.rerank import library as lib

    mock_model = MagicMock()
    mock_model.predict.return_value = [0.2, 0.9, 0.1]
    lib.clear_cache()
    with patch.object(lib, "sentence_transformers_available", return_value=True):
        with patch.object(lib, "_get_or_load", return_value=mock_model):
            scores, warning = lib.score_pairs_cross_encoder(
                QUESTION, [TAX, DNI, FAQ], model_name="mock-model"
            )
    assert warning is None
    assert scores == [0.2, 0.9, 0.1]
    mock_model.predict.assert_called_once()
