"""Contrato HTTP v1: el frontend Angular no importa el Pipeline."""

from prototipo.http.libraries import libraries_inventory, planned_pip_packages


def test_inventory_lists_s1_s4_and_planned_reduction_libs():
    data = libraries_inventory()
    ids = [phase["id"] for phase in data["phases"]]
    assert ids == ["S1", "S2", "S3", "S4", "S5", "S6", "S7"]
    in_container = {
        phase["id"] for phase in data["phases"] if phase["status"] == "en_contenedor"
    }
    assert in_container == {"S1", "S2", "S3", "S4"}
    in_image = {
        phase["id"]
        for phase in data["phases"]
        if phase["status"] == "bibliotecas_en_imagen"
    }
    assert in_image == {"S5", "S6", "S7"}
    planned = set(planned_pip_packages())
    assert "llmlingua" in planned
    assert "ragas" in planned
    assert "langchain-groq" in planned
    assert "tiktoken" in planned
    frontend_names = [item["name"] for item in data["frontend"]["used_now"]]
    assert "Angular" in frontend_names
