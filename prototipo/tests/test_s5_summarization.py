"""Summarization extractiva C3 (desacoplada de RECOMP) y secuencia C-RS."""

import pytest

from prototipo.compression.catalog import MethodCatalog
from prototipo.compression.contract import (
    BACKEND_OFFLINE,
    FAMILY_SUMMARIZE,
    META_BACKEND,
    META_EXTRACTIVE,
    META_FAMILY,
    META_METHOD,
    TechniqueInput,
)
from prototipo.compression.decorator import TechniqueDecorator, identity_chain
from prototipo.compression.modules.recomp.engine import RecompEngine
from prototipo.compression.modules.summarization.engine import SummarizationEngine
from prototipo.compression.offline.text import count_tokens, joined_text
from prototipo.compression.runner import run_compression_sequence
from prototipo.compression.sequence import load_sequence
from prototipo.compression.state import CompressionState, as_candidates, as_user_message
from prototipo.compression.techniques.recomp import RecompTechnique
from prototipo.compression.techniques.summarization import SummarizationTechnique
from prototipo.core.context import Chunk, UserMessage


pytest.importorskip("yaml")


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

CHUNKS = [Chunk(id=item["id"], text=item["text"]) for item in CANDIDATES]


def _engine(chunks=None, query=None, **params):
    inp = TechniqueInput.from_call(
        "summarization",
        list(chunks if chunks is not None else CHUNKS),
        params,
        query if query is not None else UserMessage(text=QUESTION),
    )
    return SummarizationEngine().apply(inp)


def _run_catalog(**params):
    catalog = MethodCatalog.from_file()
    technique = catalog.build("summarization")
    state = CompressionState(
        user_message=as_user_message(QUESTION),
        candidates=as_candidates(CANDIDATES),
        sequence_name="summarization",
    )
    return TechniqueDecorator(identity_chain, technique, params)(state)


def test_catalog_defaults_and_not_recomp_alias():
    catalog = MethodCatalog.from_file()
    spec = catalog.spec("summarization")
    assert spec.requires_query is True
    assert spec.default_params["max_tokens"] == 256
    assert spec.default_params["backend"] == "offline"
    technique = catalog.build("summarization")
    assert technique.default_params["backend"] == "offline"
    assert isinstance(technique, SummarizationTechnique)
    assert not isinstance(technique, RecompTechnique)
    assert technique.engine_cls is SummarizationEngine
    assert type(catalog.build("recomp")) is RecompTechnique
    assert catalog.build("recomp").engine_cls is RecompEngine


def test_decoupled_from_recomp_different_engines_and_offline_shape():
    """Mismos chunks/params: motors distintos; offline summarization ≠ rebuild RECOMP."""
    params = {"max_tokens": 40, "backend": "offline"}
    via_sum = SummarizationTechnique().compress(CHUNKS, params, UserMessage(text=QUESTION))
    via_recomp = RecompTechnique().compress(CHUNKS, params, UserMessage(text=QUESTION))
    assert [c.id for c in via_sum] != [c.id for c in via_recomp] or joined_text(
        via_sum
    ) != joined_text(via_recomp)
    assert len(via_sum) == 1 and via_sum[0].id == "summary"
    assert all(c.id != "summary" for c in via_recomp)


def test_offline_proxy_is_extractive_not_abstractive():
    out = _engine(max_tokens=40, backend="offline")
    assert out.extras["family"] == FAMILY_SUMMARIZE
    assert out.extras["extractive"] is True
    assert out.extras["mode"] == "extractive_query_aware"
    assert out.extras["abstractive"] is False
    assert out.extras["hallucination_risk"] is False
    assert out.extras["backend"] == BACKEND_OFFLINE
    assert out.extras.get("thesis_path") == "extractive_c3"
    assert any("NO es condensación abstractiva" in w for w in out.warnings)
    meta = out.chunks[0].metadata
    assert meta[META_FAMILY] == FAMILY_SUMMARIZE
    assert meta[META_EXTRACTIVE] is True
    assert meta[META_METHOD] == "summarization"
    assert meta[META_BACKEND] == BACKEND_OFFLINE
    assert count_tokens(joined_text(out.chunks)) <= 48


def test_default_backend_is_extractive_c3():
    out = _engine(max_tokens=40)
    assert out.extras["backend"] == BACKEND_OFFLINE
    assert out.extras["extractive"] is True
    assert out.extras["mode"] == "extractive_query_aware"


def test_max_tokens_respected_offline():
    state = _run_catalog(max_tokens=32, backend="offline")
    text = joined_text(state.candidates.chunks)
    assert text.strip()
    assert count_tokens(text) <= 40
    assert "DNI" in text or "RENAPER" in text or "horario" in text.lower()


def test_library_skips_or_runs_when_model_available():
    """Sin pesos en caché → None/fallback; con modelo → abstractivo extractive=false."""
    out = _engine(max_tokens=32, backend="library")
    if out.extras.get("mode") == "abstractive":
        assert out.extras["extractive"] is False
        assert out.extras["hallucination_risk"] is True
        assert out.chunks[0].metadata[META_EXTRACTIVE] is False
        assert count_tokens(joined_text(out.chunks)) <= 48
    else:
        assert out.extras.get("library_fallback") is True
        assert out.extras["mode"] == "extractive_query_aware"
        assert any("fallback offline" in w for w in out.warnings)
        pytest.skip("modelo DistilBART no disponible en caché local")


def test_crs_yaml_order_top_n_and_max_tokens():
    spec = load_sequence("rerank_then_summarization")
    assert spec.name == "rerank_then_summarization"
    assert [step.method for step in spec.steps] == ["rerank", "summarization"]
    assert spec.steps[0].params.get("top_n") == 5
    assert spec.steps[1].params.get("max_tokens") == 256
    assert spec.steps[1].params.get("backend") == "offline"


def test_crs_sequence_runs_and_respects_budget():
    origin = "\n\n".join(item["text"] for item in CANDIDATES)
    # C-RS oficial: summarization extractiva ≤256.
    reduced = run_compression_sequence(
        "rerank_then_summarization",
        user_message=QUESTION,
        candidates=CANDIDATES,
    )
    assert reduced.method_id == "rerank_then_summarization"
    out = reduced.text or joined_text(reduced.chunks or [])
    assert out.strip()
    assert count_tokens(out) <= count_tokens(origin)
    assert count_tokens(out) <= 256 + 16  # holgura de approx_tokens
    assert len(reduced.params["steps"]) == 2
    # Rerank dejó ≤5; el resumen emite un condensado (summary o fallback).
    assert reduced.chunks


def test_pack_useful_keeps_zero_score_fact_sentences_and_fills_budget():
    """Oraciones con score==0.0 (p.ej. 'o Costo: $7,500.') no se descartan antes del boost."""
    chunks = [
        Chunk(
            id="dni_cost",
            text=(
                "Trámite de DNI en el Registro de las Personas de Posadas. "
                "o Costo: $7,500. "
                "Se abona en efectivo o transferencia en la delegación. "
                "Presentar acta de nacimiento actualizada si corresponde. "
                "El comprobante de pago debe conservarse hasta la entrega."
            ),
        )
    ]
    out = _engine(
        chunks=chunks,
        query=UserMessage(text="¿Cuánto sale el DNI?"),
        max_tokens=256,
        backend="offline",
        scorer="tramite",
        prefer_facts=True,
    )
    text = joined_text(out.chunks)
    assert "$7,500" in text
    # Aprovecha el presupuesto rellenando en orden original (no corta en 1 sola oración).
    assert "comprobante de pago" in text
    assert count_tokens(text) <= 256

