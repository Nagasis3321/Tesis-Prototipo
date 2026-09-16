import os
from pathlib import Path

from prototipo.adapters.elmisio.retrieval_stack import compute_kb_fingerprint
from prototipo.http.knowledge import MIN_CATEGORIES, MIN_PDFS, probe_knowledge_base


def test_elmisio_resumido_documents_are_present():
    report = probe_knowledge_base()
    assert report["ok"] is True, report
    assert report["documents"] >= MIN_PDFS
    assert len(report["categories"]) >= MIN_CATEGORIES
    assert report["faiss_files"] > 0
    names = {row["name"] for row in report["categories"]}
    assert "Registro nacional de las personas" in names
    assert "Boleto estudiantil gratuito" in names
    for row in report["categories"]:
        assert row["count"] >= 1
        assert all(name.lower().endswith(".pdf") for name in row["pdfs"])


def test_kb_fingerprint_ignores_mtime(tmp_path: Path):
    kb = tmp_path / "base"
    (kb / "Cat").mkdir(parents=True)
    pdf = kb / "Cat" / "doc.pdf"
    pdf.write_bytes(b"%PDF-1.4 test")
    first = compute_kb_fingerprint(kb)
    os.utime(pdf, (1_000_000, 2_000_000))
    second = compute_kb_fingerprint(kb)
    assert first == second
    assert len(first) == 64
