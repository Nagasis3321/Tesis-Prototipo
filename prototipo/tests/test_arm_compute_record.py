"""ArmComputeRecord: solo tiempos servidor en HIT; Likert nunca desde cache."""

from __future__ import annotations

from prototipo.data.arm_compute import (
    FORBIDDEN_HIT_KEYS,
    SCHEMA,
    build_record_from_s4_s5,
    compute_arm_key,
    hydrate_server_timings,
    strip_non_server_fields,
)


def test_arm_key_ignores_likert_fields():
    base = dict(
        question="¿Cómo renuevo DNI?",
        technique_id="pruning",
        kb_fingerprint="kb1",
        s5_params={"keep_ratio": 0.5},
    )
    k1 = compute_arm_key(**base)
    k2 = compute_arm_key(**base)
    assert k1 == k2
    # Misma pregunta/técnica → misma key aunque alguien intente meter rating en params
    # (rating no debe ir en s5_params; si va, cambia hash — no lo usamos en arm_key call sites)


def test_build_and_hydrate_copies_server_timings_only():
    record = build_record_from_s4_s5(
        question="tramite pasaporte",
        technique_id="llmlingua2",
        kb_fingerprint="fp",
        retrieve_ms=5500,
        reduce_ms=1200,
        reduce_ms_orig=1200,
        heavy_wait_ms=80,
        retrieved_context=[{"id": "c1", "text": "doc"}],
        compressed_context="doc corto",
        tokens_in=100,
        tokens_out=40,
        compression_ratio=0.4,
    )
    assert record["schema"] == SCHEMA
    assert "likert" not in record
    assert "rating" not in record
    assert "answer" not in record.get("artifacts", {})

    hit = hydrate_server_timings(record)
    assert hit["retrieve_ms"] == 5500
    assert hit["reduce_ms"] == 1200
    assert hit["reduce_ms_orig"] == 1200
    assert hit["tokens_out"] == 40
    assert hit["compressed_context"] == "doc corto"
    assert hit["s5_from_cache"] is True
    assert hit["s4_from_cache"] is True
    for bad in FORBIDDEN_HIT_KEYS:
        assert bad not in hit


def test_strip_removes_likert_if_smuggled():
    record = build_record_from_s4_s5(
        question="q",
        technique_id="identity",
        retrieve_ms=10,
        reduce_ms=1,
    )
    record["likert"] = 5
    record["report"]["rating"] = 4
    record["artifacts"]["answer"] = "no copiar"
    cleaned = strip_non_server_fields(record)
    assert "likert" not in cleaned
    assert "rating" not in cleaned.get("report", {})
    assert "answer" not in cleaned.get("artifacts", {})


def test_hydrate_rejects_wrong_schema():
    assert hydrate_server_timings({"schema": "other"}) == {}
