"""Catálogo de temas y modelos del paso 3. Sin LLM ni KB embebida."""

from prototipo.evaluation.prompts_catalog import normalize_prompt, prompts_catalog


def test_prompts_catalog_has_nine_kb_topics_and_campaign_models():
    body = prompts_catalog()
    assert body["n_topics"] == 9
    assert body["n_questions"] >= 30
    names = [row["category"] for row in body["topics"]]
    assert names[0] == "Registro nacional de las personas"
    assert "Hospital Madariaga" in names
    assert "Policia de Misiones" in names
    for topic in body["topics"]:
        assert topic["blurb"]
        assert topic["guide"]
        assert topic["ask"]
        assert topic["count"] >= 1


def test_prompts_catalog_orders_models_by_topic_and_keeps_ids():
    body = prompts_catalog()
    ids = [row["id"] for row in body["questions"]]
    assert "Q01" in ids
    assert "Q13" in ids
    assert "Q30" in ids
    first = body["questions"][0]
    assert first["id"] == "Q01"
    assert "DNI" in first["prompt"]
    categories = {row["category"] for row in body["questions"]}
    assert "Energia de Misiones SA" in categories
    assert "Boleto estudiantil gratuito" in categories
    prompts = {row["prompt"] for row in body["questions"]}
    assert "¿Qué es el boleto estudiantil provincial?" in prompts


def test_prompts_catalog_keeps_models_grouped_in_topic_order():
    body = prompts_catalog()
    order = [row["category"] for row in body["topics"]]
    last = -1
    for question in body["questions"]:
        if question["category"] not in order:
            continue
        idx = order.index(question["category"])
        assert idx >= last
        last = idx
    assert last >= 0


def test_normalize_prompt_collapses_punctuation_and_accents():
    left = normalize_prompt("¿Cómo tramito el DNI en RENAPER?")
    right = normalize_prompt("como tramito el dni en renaper")
    assert left == right
