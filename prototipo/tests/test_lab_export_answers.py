"""Exportación detallada de respuestas generadas (ficha A/B/C)."""

from prototipo.lab.export import (
    csv_answers_completo,
    csv_answers_detail,
    csv_answers_metricas,
    csv_answers_metricas_usuario,
    csv_answers_usuarios,
    text_answers_detail,
)


def _arm(**overrides):
    row = {
        "id": "TR-1",
        "participant_id": "P-1",
        "query_id": "G01",
        "query": "¿Cómo tramito el DNI en RENAPER?",
        "answer": "Debés sacar turno en RENAPER.",
        "method_id": "rerank_then_truncate",
        "compare_label": "B",
        "conversation_id": "10",
        "tokens_in": 3189,
        "tokens_out": 331,
        "latency_ms": 33490,
        "retrieve_ms": 21660,
        "reduce_ms": 48,
        "reduce_done_from_t0_ms": 25430,
        "llm_send_from_t0_ms": 25430,
        "llm_ms": 8060,
        "answer_from_t0_ms": 33490,
        "tokens_received": 4961,
        "tokens_reduced_to": 200,
        "tokens_cut": 4761,
        "processing_speed_tok_s": 103354.2,
        "cost_claude_usd": 0.0145,
        "cost_groq_usd": 0.0021,
        "retrieved": 5,
        "s4_fallback": False,
        "kb_fingerprint": "kb:elmisio:resumido:a3f2",
        "api_version": "v1",
        "eval_kind": "compare",
        "likert": {"utilidad": 5, "completitud": 5},
        "compare_choice": "B",
        "compare_winner_id": "rerank_then_truncate",
        "justification": "Más clara para el trámite",
        "ragas": {
            "status": "ready",
            "faithfulness": 0.80,
            "answer_relevancy": None,
            "context_precision": None,
        },
        "at": "2026-09-18T12:00:00Z",
    }
    row.update(overrides)
    return row


def _state(traces, *, extra_people=None):
    people = [
        {
            "id": "P-1",
            "code": "T-AAA",
            "first_name": "Ana",
            "last_name": "Paz",
            "email": "ana@example.com",
            "dni": "40111222",
            "status": "complete",
        }
    ]
    if extra_people:
        people.extend(extra_people)
    return {"participants": people, "traces": traces}


def test_text_answers_detail_includes_card_metrics_and_extras():
    traces = [
        _arm(),
        _arm(
            id="TR-2",
            method_id="truncate_chars",
            compare_label="C",
            answer="El DNI se tramita en RENAPER con turno web.",
            tokens_in=3350,
            tokens_out=283,
            latency_ms=32480,
            reduce_ms=27,
            reduce_done_from_t0_ms=25410,
            llm_send_from_t0_ms=25410,
            llm_ms=7070,
            answer_from_t0_ms=32480,
            tokens_reduced_to=300,
            tokens_cut=4661,
            processing_speed_tok_s=183740.7,
            cost_claude_usd=0.0143,
            cost_groq_usd=0.0022,
            likert=None,
            compare_choice=None,
            compare_winner_id=None,
            justification="",
        ),
    ]
    text = text_answers_detail(_state(traces))

    assert "Detalle de respuestas generadas" in text
    assert "Consultas: 1 · Respuestas: 2" in text
    assert "Usuario: Ana Paz" in text
    assert "Consulta: ¿Cómo tramito el DNI en RENAPER?" in text
    assert "Elegida: opción B" in text
    assert "Opción B  Rerank + truncado Preferida" in text
    assert "Pipeline: rerank_then_truncate" in text
    assert "RAGAS Faithfulness 0.80 · Relevancy — · Precision — (listo)" in text
    assert "Tokens LLM in 3189 · out 331 mejor" in text
    assert "Contexto recibidos 4961 · reducidos a 200 · recortados 4761 · recorte 96% mejor" in text
    assert "Latencia total 33.49 s" in text
    assert "Tiempos T_retrieve 21.66 s · T_comp 48 ms" in text
    assert "Hitos desde t0 reduce listo 25.43 s · envío LLM 25.43 s · respuesta 33.49 s" in text
    assert "Velocidad 103354.2 tok/s (compresión)" in text
    assert "Costo est. Claude $0.0145 · Groq $0.0021 mejor" in text
    assert "Valoración humana Útil 5/5 · Completa 5/5 (opción preferida)" in text
    assert "Opción C  Truncado" in text
    assert "Pipeline: truncate_chars" in text
    assert "Tokens LLM in 3350 · out 283" in text
    assert "Latencia total 32.48 s mejor" in text
    assert "T_comp 27 ms mejor" in text
    assert "T_inf 7.07 s mejor" in text
    assert "Velocidad 183740.7 tok/s (compresión)" in text
    assert "Respuesta: Debés sacar turno en RENAPER." in text
    assert "Respuesta: El DNI se tramita en RENAPER con turno web." in text
    assert "Justificación: Más clara para el trámite" in text
    assert "Trace ID: TR-1" in text


def test_csv_answers_detail_one_row_per_generated_answer():
    traces = [
        _arm(),
        _arm(
            id="TR-2",
            method_id="truncate_chars",
            compare_label="C",
            tokens_in=3350,
            likert=None,
            compare_choice=None,
            compare_winner_id=None,
        ),
    ]
    csv = csv_answers_detail(_state(traces))
    lines = [line for line in csv.splitlines() if line.strip()]
    assert lines[0].startswith("n_consulta,usuario,codigo")
    assert "respuesta" in lines[0]
    assert "tokens_cut" in lines[0]
    assert "processing_speed_tok_s" in lines[0]
    assert "cost_claude_usd" in lines[0]
    assert len(lines) == 3
    body = "\n".join(lines[1:])
    assert "Rerank + truncado" in body
    assert "truncate_chars" in body
    assert "Debés sacar turno en RENAPER." in body
    assert "Ana Paz" in body


def test_excluded_participant_is_omitted_from_detail_export():
    traces = [
        _arm(),
        _arm(
            id="TR-X",
            participant_id="P-X",
            conversation_id="99",
            answer="no debería exportarse",
        ),
    ]
    state = _state(
        traces,
        extra_people=[
            {
                "id": "P-X",
                "code": "T-XXX",
                "first_name": "Nada",
                "last_name": "Ver",
                "status": "excluded",
            }
        ],
    )
    text = text_answers_detail(state)
    assert "no debería exportarse" not in text
    assert "Ana Paz" in text
    csv = csv_answers_detail(state)
    assert "no debería exportarse" not in csv
    assert csv.count("\n") >= 1


def test_empty_state_has_header_only():
    text = text_answers_detail({"participants": [], "traces": []})
    assert "No hay respuestas generadas para exportar." in text
    csv = csv_answers_detail({"participants": [], "traces": []})
    assert csv.startswith("n_consulta,")
    assert len(csv.splitlines()) == 1


def test_answers_metricas_omits_user_and_keeps_ragas_likert():
    traces = [
        _arm(),
        _arm(
            id="TR-2",
            method_id="truncate_chars",
            compare_label="C",
            answer="El DNI se tramita en RENAPER con turno web.",
            likert=None,
            compare_choice=None,
            compare_winner_id=None,
        ),
    ]
    csv = csv_answers_metricas(_state(traces))
    header = csv.splitlines()[0]
    assert "consulta" in header
    assert "respuestas_ofrecidas" in header
    assert "seleccion_tecnica" in header
    assert "likert_utilidad" in header
    assert "ragas_faithfulness_por_tecnica" in header
    assert "usuario" not in header
    assert "email" not in header
    body = "\n".join(csv.splitlines()[1:])
    assert "Ana Paz" not in body
    assert "¿Cómo tramito el DNI en RENAPER?" in body
    assert "rerank_then_truncate" in body


def test_answers_usuarios_includes_user_without_metrics():
    csv = csv_answers_usuarios(_state([_arm()]))
    header = csv.splitlines()[0]
    assert "usuario" in header
    assert "email" in header
    assert "respuestas_ofrecidas" in header
    assert "likert_utilidad" not in header
    assert "ragas_faithfulness_seleccion" not in header
    assert "Ana Paz" in csv


def test_answers_metricas_usuario_and_completo_columns():
    traces = [
        _arm(),
        _arm(
            id="TR-2",
            method_id="truncate_chars",
            compare_label="C",
            likert=None,
            compare_choice=None,
            compare_winner_id=None,
        ),
    ]
    state = _state(traces)
    mid = csv_answers_metricas_usuario(state)
    full = csv_answers_completo(state)
    mid_header = mid.splitlines()[0]
    full_header = full.splitlines()[0]
    assert "usuario" in mid_header
    assert "likert_utilidad" in mid_header
    assert "ragas_faithfulness_seleccion" in mid_header
    assert "tokens_in_seleccion" not in mid_header
    assert "tokens_in_seleccion" in full_header
    assert "justificacion" in full_header
    assert "Más clara para el trámite" in full
    assert len(mid.splitlines()) == 2
    assert len(full.splitlines()) == 2
