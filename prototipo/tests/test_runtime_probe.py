from prototipo.http.runtime import IMAGE_IMPORTS, probe_image_imports


def test_probe_reports_every_catalogued_module():
    report = probe_image_imports()
    assert set(report["packages"]) == set(IMAGE_IMPORTS)
    assert "missing" in report
    assert isinstance(report["ok"], bool)
    assert "fastapi" in report["packages"]
    assert "knowledge" in report
    assert "documents" in report["knowledge"]
