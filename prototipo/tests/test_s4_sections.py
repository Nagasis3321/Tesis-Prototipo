"""S4 por secciones: títulos numerados vs pasos, selección por tema y procedencia."""

from __future__ import annotations

from prototipo.core.context import Chunk
from prototipo.generation.s4_sections import (
    clean_pdf_text,
    select_sections,
    split_sections,
    topic_terms,
)

RENAPER = """1. Centros de Documentación RENAPER en Misiones  
• RENAPER ANSES Posadas  
o Trámites: DNI, Pasaporte, DNI Exprés, Pasaporte Exprés.  
 
2. DNI en el Celular  
• Pasos: 
1. Descargar "Mi Argentina".  
2. Crear cuenta y validar identidad.  
3. Seleccionar nombre en la app para asociar DNI.  
 
3. Consultar Último DNI Vigente  
• Ingresar a:  https://tramites.renaper.gob.ar/mi_ejemplar/  y completar datos.  
 
4. Pasaporte  
• Requisitos : 
o DNI vigente.  
• Costos: 
o Normal: $70,000 (10 años adultos / 5 años menores).  
"""

SALUD = """Rotavirus  
• Vacunación : 
o Población objetivo : Bebés desde 2 meses.  
o Lugar: Hospitales y centros de salud públicos (gratis, sin orden médica).  
 
Gripe (Influenza)  
• Vacunación : 
o Dosis: Anual, intramuscular (brazo).  
"""


def test_numbered_steps_are_not_sections():
    titles = [s.title for s in split_sections(RENAPER)]
    assert titles == [
        "1. Centros de Documentación RENAPER en Misiones",
        "2. DNI en el Celular",
        "3. Consultar Último DNI Vigente",
        "4. Pasaporte",
    ]


def test_unnumbered_headings():
    titles = [s.title for s in split_sections(SALUD)]
    assert titles == ["Rotavirus", "Gripe (Influenza)"]


def test_clean_pdf_text_joins_url_gaps_and_colons():
    out = clean_pdf_text("• Requisitos : x\nhttps://a.gob.ar/mapa -centros-de -renaper")
    assert "Requisitos: x" in out
    assert "https://a.gob.ar/mapa-centros-de-renaper" in out
    wrapped = clean_pdf_text("• Ver: https://x.gob.ar/wp -\ncontent/uploads/a.pdf .\n• Otro")
    assert "https://x.gob.ar/wp-content/uploads/a.pdf" in wrapped
    assert "\n• Otro" in wrapped
    both = clean_pdf_text("https://a.gob.ar/mapa -centros-de-documentacion -\nrenaper  \n")
    assert both == "https://a.gob.ar/mapa-centros-de-documentacion-renaper"


def test_costo_intent_prefers_sections_with_amounts():
    text = (
        "1. DNI en el Celular\n• Requisitos: DNI vigente y app.\n\n"
        "2. DNI 24 Horas\n• Costo: $29,500.\n\n"
        "3. DNI Exprés\n• Costo: $18,500.\n"
    )
    picked, _ = select_sections(
        [Chunk(id="r", text=text, metadata={"category": "RENAPER"})],
        "¿Cuánto sale el arancel del DNI?",
        intent="costo",
        budget=2800,
        max_n=2,
    )
    titles = [c.metadata["s4_section_title"] for c in picked]
    assert titles == ["2. DNI 24 Horas", "3. DNI Exprés"]


def test_topic_beats_intent_words():
    terms = dict(topic_terms("¿Qué necesito para sacar el pasaporte en RENAPER?"))
    assert terms["pasapo"] == 1.0
    assert terms["renape"] < 0.5
    assert "necesito" not in terms


def test_select_sections_picks_pasaporte_with_provenance():
    chunks = [
        Chunk(id="r", text=RENAPER, score=0.03, metadata={"category": "Registro nacional de las personas"})
    ]
    picked, info = select_sections(
        chunks,
        "¿Qué necesito para sacar el pasaporte en RENAPER?",
        intent="requisitos",
        budget=2800,
        max_n=4,
    )
    first = picked[0]
    assert first.metadata["s4_section_title"] == "4. Pasaporte"
    assert first.metadata["s4_source"] == "Registro nacional de las personas"
    assert first.metadata["s4_source_chunk_id"] == "r"
    assert "pasapo" in first.metadata["s4_matched_terms"]
    assert "$70,000" in first.text
    assert not first.text.startswith("…")
    assert info["s4_topic_miss"] is False
    assert info["s4_docs"][0]["picked"][0] == "4. Pasaporte"


def test_select_sections_across_documents():
    chunks = [
        Chunk(id="h", text="Solicitud de Turnos\n• Online: ALEGRAMED\n", metadata={"category": "Hospital Madariaga"}),
        Chunk(id="s", text=SALUD, metadata={"category": "Salud publica"}),
    ]
    picked, _ = select_sections(
        chunks,
        "¿Necesito turno para vacunar a un nene?",
        intent="requisitos",
        budget=2800,
        max_n=4,
    )
    sources = {c.metadata["s4_source"] for c in picked}
    assert "Salud publica" in sources
    assert any("sin orden médica" in c.text for c in picked)
