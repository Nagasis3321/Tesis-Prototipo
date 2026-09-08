"""Utilidades léxicas compartidas por los motores S5 offline."""

from prototipo.compression.offline.text import (
    STOPWORDS,
    bow_cosine,
    clone_chunk,
    count_tokens,
    fold,
    joined_text,
    overlap_score,
    param_float,
    param_int,
    query_text,
    split_sentences,
    token_spans,
    tokenize,
)
from prototipo.core.context import Chunk, UserMessage


def test_fold_strips_accents_and_lowercases():
    assert fold("RENAPER") == "renaper"
    assert fold("Inscripción") == "inscripcion"
    assert fold("Ñandú") == "nandu"


def test_tokenize_keeps_spanish_words_and_digits():
    tokens = tokenize("DNI: 8 a 14. Sede Posadas.")
    assert "dni" in tokens
    assert "8" in tokens
    assert "14" in tokens
    assert "posadas" in tokens


def test_overlap_ignores_stopwords_and_measures_query_coverage():
    query = "cuál es el horario de DNI en RENAPER"
    dni = "Inscripción de DNI en RENAPER. Horario de 8 a 14."
    tax = "El impuesto inmobiliario se paga en rentas."
    assert overlap_score(query, dni) > overlap_score(query, tax)
    assert overlap_score(query, dni) > 0
    assert overlap_score("", dni) == 0.0
    assert overlap_score(query, "") == 0.0
    assert {"el", "de", "en"} <= STOPWORDS


def test_bow_cosine_differs_from_overlap_on_repeated_terms():
    query = "dni horario"
    cover = "dni horario sede requisitos foto partida arancel formulario."
    repeat = "dni dni dni dni."
    assert overlap_score(query, cover) > overlap_score(query, repeat)
    assert bow_cosine(query, repeat) > bow_cosine(query, cover)


def test_split_sentences_keeps_legal_clauses():
    text = (
        "El horario de RENAPER es de 8 a 14. "
        "Salvo que el feriado lo suspenda. "
        "La sede queda en Posadas."
    )
    parts = split_sentences(text)
    assert len(parts) == 3
    assert parts[1].startswith("Salvo que")
    assert split_sentences("") == []
    assert split_sentences("   ") == []


def test_param_helpers_treat_blank_as_default():
    assert param_int({}, "max_chars", 1200) == 1200
    assert param_int({"max_chars": None}, "max_chars", 1200) == 1200
    assert param_int({"max_chars": ""}, "max_chars", 1200) == 1200
    assert param_int({"max_chars": "80"}, "max_chars", 1200) == 80
    assert param_float({"keep_ratio": "0.4"}, "keep_ratio", 0.5) == 0.4
    assert param_float({"keep_ratio": None}, "keep_ratio", 0.5) == 0.5


def test_query_text_accepts_message_string_and_none():
    assert query_text(UserMessage(text="  ¿horario?  ")) == "¿horario?"
    assert query_text("pregunta") == "pregunta"
    assert query_text(None) == ""
    assert query_text(UserMessage(text="")) == ""


def test_clone_chunk_does_not_share_metadata():
    original = Chunk(id="a", text="horario", metadata={"src": "kb"})
    cloned = clone_chunk(original, text="otro")
    cloned.metadata["src"] = "mutado"
    assert original.text == "horario"
    assert original.metadata == {"src": "kb"}
    assert cloned.text == "otro"
    assert cloned.id == "a"


def test_joined_text_skips_empty_and_count_tokens_matches_s2():
    chunks = [
        Chunk(id="a", text="Horario RENAPER."),
        Chunk(id="b", text=""),
        Chunk(id="c", text="Sede Posadas."),
    ]
    joined = joined_text(chunks)
    assert joined == "Horario RENAPER.\n\nSede Posadas."
    assert count_tokens(joined) == max(1, len(joined) // 4)


def test_token_spans_preserve_surface_offsets():
    text = "DNI en RENAPER"
    spans = token_spans(text)
    surfaces = [text[start:end] for _, start, end in spans]
    assert surfaces == ["DNI", "en", "RENAPER"]
    assert [tok for tok, _, _ in spans] == ["dni", "en", "renaper"]
