"""Candado S1–S4 de ElMisio: payload del front → retrieve real. Sin Groq ni S5."""

from __future__ import annotations

import re
import unicodedata
from collections import Counter
from pathlib import Path
from unittest.mock import Mock

import pytest

from prototipo.adapters.elmisio.retriever import ElMisioHybridRetriever
from prototipo.adapters.elmisio.retrieval_stack import compute_kb_fingerprint
from prototipo.core.identity import IdentityRetriever
from prototipo.core.turn import elmisio_s4_manager

yaml = pytest.importorskip("yaml")

pytestmark = pytest.mark.elmisio_s4

GOLDENS = Path(__file__).resolve().parent / "goldens"
FINGERPRINT_FILE = GOLDENS / "kb_fingerprint.txt"
QUERIES_FILE = GOLDENS / "s4_queries.yaml"
FINGERPRINT_MSG = "actualizá goldens/kb_fingerprint.txt y revisá s4_queries.yaml"

# Un turno assistant no forma pares → retrieve no usa preguntas previas.
_SIN_PARES = [{"role": "assistant", "content": "."}]


def _fold(text: str) -> str:
    if not text:
        return ""
    stripped = unicodedata.normalize("NFKD", text)
    stripped = "".join(ch for ch in stripped if not unicodedata.combining(ch))
    stripped = stripped.lower()
    return re.sub(r"[^a-z0-9]+", " ", stripped).strip()


def _front(question: str, conversation_id: int = 1, history: list | None = None) -> dict:
    return {
        "question": question,
        "conversation_id": conversation_id,
        "history": list(history) if history is not None else list(_SIN_PARES),
    }


def _load_cases() -> list[dict]:
    data = yaml.safe_load(QUERIES_FILE.read_text(encoding="utf-8"))
    cases = list((data or {}).get("cases") or [])
    if not cases:
        raise AssertionError(f"{QUERIES_FILE.name} no tiene cases")
    return cases


def _chunk_categories(chunk) -> list[str]:
    meta = chunk.metadata or {}
    raw = [
        meta.get("category"),
        meta.get("category_norm"),
        meta.get("categoria"),
    ]
    return [_fold(str(value)) for value in raw if value]


def _matches_category(chunk, names: list[str]) -> bool:
    observed = _chunk_categories(chunk)
    for name in names:
        wanted = _fold(name)
        if not wanted:
            continue
        for got in observed:
            if wanted == got or wanted in got or got in wanted:
                return True
    return False


def _matches_text(chunk, keywords: list[str]) -> bool:
    blob = _fold(chunk.text or "")
    return any(_fold(word) and _fold(word) in blob for word in keywords)


def _chunk_hits_expect(chunk, expect: dict) -> bool:
    return _matches_category(chunk, expect.get("category_any") or []) or _matches_text(
        chunk, expect.get("text_contains_any") or []
    )


def _dominant_category(chunks) -> str | None:
    labels = []
    for chunk in chunks:
        raw = (
            (chunk.metadata or {}).get("category")
            or (chunk.metadata or {}).get("categoria")
            or (chunk.metadata or {}).get("category_norm")
            or ""
        )
        folded = _fold(str(raw))
        if folded:
            labels.append(folded)
    if not labels:
        return None
    return Counter(labels).most_common(1)[0][0]


def _golden_fingerprint() -> str:
    text = FINGERPRINT_FILE.read_text(encoding="utf-8").strip()
    if not text:
        raise AssertionError(f"{FINGERPRINT_FILE.name} está vacío")
    return text.splitlines()[0].strip()


@pytest.fixture(scope="session")
def s4_manager(elmisio_retrieval_stack):
    manager = elmisio_s4_manager()
    retriever = manager.pipeline.retriever
    assert isinstance(retriever, ElMisioHybridRetriever)
    assert not isinstance(retriever, IdentityRetriever)
    retriever._stack = elmisio_retrieval_stack
    return manager


def test_s1_front_question_and_conversation_id(s4_manager):
    question = "¿Cómo tramito el DNI en un centro RENAPER de Posadas?"
    inbound = _front(
        question,
        conversation_id=17,
        history=[
            {"role": "user", "content": "Hola"},
            {"role": "assistant", "content": "Hola, soy ElMisio."},
        ],
    )
    result = s4_manager.run_until_s4(inbound)
    assert result.user_message.text == question
    assert result.user_message.conversation_id == 17
    assert result.kb_fingerprint == _golden_fingerprint(), FINGERPRINT_MSG


def test_s1_s4_multiturn_dni_horario_uses_history(s4_manager):
    follow = "¿y el horario?"
    history = [
        {"role": "user", "content": "¿Cómo saco o renuevo el DNI en RENAPER?"},
        {"role": "assistant", "content": "Podés tramitarlo en un centro RENAPER con turno."},
    ]
    with_history = s4_manager.run_until_s4(
        _front(follow, conversation_id=22, history=history)
    )
    solo = s4_manager.run_until_s4(_front(follow, conversation_id=23, history=_SIN_PARES))

    chunks = with_history.candidates.chunks
    assert chunks, "el follow-up con historial DNI no trajo chunks"
    ids_hist = [chunk.id for chunk in chunks]
    ids_solo = [chunk.id for chunk in solo.candidates.chunks]
    texts_hist = [chunk.text for chunk in chunks]
    texts_solo = [chunk.text for chunk in solo.candidates.chunks]
    prev_category = ["Registro nacional de las personas"]
    includes_prev = any(_matches_category(chunk, prev_category) for chunk in chunks)
    not_identical = ids_hist != ids_solo or texts_hist != texts_solo
    assert not_identical or includes_prev


def test_s4_new_tramite_retrieves_kb_not_previous_organismo(s4_manager):
    history = [
        {"role": "user", "content": "¿Cómo tramito el DNI en un centro RENAPER de Posadas?"},
        {"role": "assistant", "content": "Turno online y DNI anterior."},
        {"role": "user", "content": "¿Dónde pago el impuesto inmobiliario de ATM?"},
        {"role": "assistant", "content": "Rapipago o la extranet de ATM."},
    ]
    result = s4_manager.run_until_s4(
        _front(
            "¿Cómo denuncio un corte de luz ante EMSA?",
            conversation_id=24,
            history=history,
        )
    )
    chunks = result.candidates.chunks
    assert chunks, "la pregunta de EMSA debe traer chunks de la fuente de verdad"
    emsa_cat = ["Energia de Misiones SA"]
    assert any(_matches_category(chunk, emsa_cat) or _matches_text(chunk, ["emsa"]) for chunk in chunks)
    dominant = _dominant_category(chunks)
    if dominant:
        assert "registro nacional" not in dominant
        assert "agencia tributaria" not in dominant


@pytest.mark.parametrize("case", _load_cases(), ids=lambda case: case["id"])
def test_s4_golden_retrieval(s4_manager, case):
    expect = case["expect"]
    result = s4_manager.run_until_s4(_front(case["question"], conversation_id=100))
    chunks = result.candidates.chunks
    min_n = int(expect.get("min_chunks", 1))
    max_n = int(expect.get("max_chunks", 7))
    assert min_n <= len(chunks) <= max_n
    for chunk in chunks:
        assert chunk.id and str(chunk.id).strip()
        assert chunk.text and str(chunk.text).strip()
    assert any(_chunk_hits_expect(chunk, expect) for chunk in chunks)


def test_s4_distinct_tramites_do_not_share_dominant_category(s4_manager):
    cases = {case["id"]: case for case in _load_cases()}
    pairs = []
    for case in cases.values():
        other_id = case.get("distinct_from")
        if not other_id:
            continue
        if other_id not in cases:
            raise AssertionError(f"{case['id']}.distinct_from={other_id!r} no existe")
        pairs.append((case, cases[other_id]))
    assert pairs, "hace falta al menos un par distinct_from en s4_queries.yaml"
    for left, right in pairs:
        left_res = s4_manager.run_until_s4(_front(left["question"], conversation_id=200))
        right_res = s4_manager.run_until_s4(_front(right["question"], conversation_id=201))
        left_dom = _dominant_category(left_res.candidates.chunks)
        right_dom = _dominant_category(right_res.candidates.chunks)
        assert left_dom and right_dom
        assert left_dom != right_dom, (
            f"{left['id']} y {right['id']} comparten categoría dominante {left_dom!r}"
        )


def test_s4_kb_fingerprint_matches_golden():
    golden = _golden_fingerprint()
    actual = compute_kb_fingerprint()
    assert actual == golden, FINGERPRINT_MSG


def test_s4_uses_real_elmisio_hybrid_retriever(s4_manager, elmisio_retrieval_stack):
    retriever = s4_manager.pipeline.retriever
    assert type(retriever) is ElMisioHybridRetriever
    assert not isinstance(retriever, IdentityRetriever)
    assert retriever.kb_fingerprint() == _golden_fingerprint(), FINGERPRINT_MSG
    assert elmisio_retrieval_stack.fingerprint == _golden_fingerprint(), FINGERPRINT_MSG
    from App.services.retrieval import get_context_docs_with_soft_routing

    assert get_context_docs_with_soft_routing.__module__ == "App.services.retrieval"
    assert not isinstance(get_context_docs_with_soft_routing, Mock)
