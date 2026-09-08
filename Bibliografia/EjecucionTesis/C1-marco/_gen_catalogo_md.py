# Genera catalogo.md desde catalogo.yaml
from __future__ import annotations

from collections import Counter
from pathlib import Path

ROOT = Path(__file__).parent
text = (ROOT / "catalogo.yaml").read_text(encoding="utf-8")
items: list[dict] = []
cur: dict | None = None
for line in text.splitlines():
    if line.startswith("  - id: "):
        if cur:
            items.append(cur)
        cur = {"id": line.split(": ", 1)[1].strip()}
    elif cur and line.startswith("    ") and ": " in line:
        k, v = line.strip().split(": ", 1)
        cur[k] = v.strip().strip('"')
if cur:
    items.append(cur)

order = [
    "fundamentos",
    "tokenizacion",
    "rag",
    "retrieval",
    "rerank",
    "compresion_hard",
    "compresion_soft",
    "long_context",
    "evaluacion",
    "benchmark",
    "survey",
    "software",
    "tesis",
]
titles = {
    "fundamentos": "Fundamentos de LLM / Transformer",
    "tokenizacion": "Tokenización (S2) — solo marco teórico",
    "rag": "Arquitectura RAG",
    "retrieval": "Retrieval denso/léxico e índices (S3–S4)",
    "rerank": "Re-ranking / late interaction",
    "compresion_hard": "Compresión hard (texto que Groq puede leer)",
    "compresion_soft": "Compresión soft / embeddings (límite Groq)",
    "long_context": "Contexto largo y KV-cache (contraste, no S5)",
    "evaluacion": "Evaluación (S7)",
    "benchmark": "Benchmarks y datasets",
    "survey": "Surveys",
    "software": "Repositorios, bibliotecas y frameworks",
    "tesis": "Tesis, TFC y trabajos similares",
}


def esc(s: str) -> str:
    return s.replace("|", "\\|")


lines: list[str] = [
    f"# Catálogo C1 — {len(items)} citas distintas",
    "",
    "Fuente machine-readable: [`catalogo.yaml`](catalogo.yaml) (regenerar con `_gen_catalogo.py`).",
    "Núcleo de 12 (qué es / qué NO es): [`nucleo-reduccion.md`](nucleo-reduccion.md).",
    "Mapa al prototipo: [`mapa-al-prototipo.md`](mapa-al-prototipo.md).",
    "Tesis similares (comparación): [`tesis-y-trabajos-similares.md`](tesis-y-trabajos-similares.md).",
    "",
    "**No cierra C1** en seguimiento: esto es el mapa de relevancia ampliado (criterio: set documentado + URLs). Faltan fichas largas de keys del PDF.",
    "",
    "## Cómo contar",
    "",
    "- Una fila = un `id` único.",
    "- Un paper y su repo oficial son **dos** citas (ciencia vs artefacto).",
    "- `ya_en_anteproyecto: true` = las 45 keys ya en los `.bib` del Anteproyecto.",
    "- `peer_review`: alto (venue), medio (preprint/demo), na (software/tesis).",
    "",
    "| Familia | N |",
    "|---------|---|",
]
c = Counter(i["familia"] for i in items)
for fam in order:
    lines.append(f"| {titles[fam]} | {c[fam]} |")
lines.append(f"| **Total** | **{len(items)}** |")
lines.append("")

for fam in order:
    subset = [i for i in items if i["familia"] == fam]
    lines.append(f"## {titles[fam]} ({len(subset)})")
    lines.append("")
    lines.append("| id | tipo | año | etapa | URL | Relevancia ElMisio |")
    lines.append("|----|------|------|-------|-----|-------------------|")
    for i in subset:
        url = i.get("url", "")
        lines.append(
            f"| `{i['id']}` | {i.get('tipo', '')} | {i.get('anio', '')} | {i.get('etapa', '')} | [link]({url}) | {esc(i.get('relevancia', ''))} |"
        )
    lines.append("")

(ROOT / "catalogo.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
print("wrote catalogo.md", len(items))
