"""Retrieve léxico sobre PDFs ElMisio para la campaña S5."""

import pytest

pypdf = pytest.importorskip("pypdf")

from prototipo.adapters.elmisio.retrieval_stack import knowledge_base_root
from prototipo.evaluation.campaign_s5.kb_lexical import load_kb_pages, retrieve_kb_pages


@pytest.mark.skipif(not knowledge_base_root().is_dir(), reason="KB ElMisio ausente")
def test_kb_pages_load_and_retrieve_dni():
    pages = load_kb_pages()
    assert len(pages) >= 9
    hits = retrieve_kb_pages("¿Cómo tramito el DNI en RENAPER Posadas?", top_k=7)
    assert len(hits) == 7
    blob = " ".join(item["text"].lower() for item in hits)
    assert "renaper" in blob or "dni" in blob
