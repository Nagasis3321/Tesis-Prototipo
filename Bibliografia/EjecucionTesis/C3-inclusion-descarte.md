# C3 — Inclusión / descarte (corte prototipo 1.2)

Documento de decisión para congelar técnicas y bibliotecas del experimento ElMisio.
Fecha de corte: 2026-12-05. No sustituye la campaña (OE5); fija el set reproducible.

## Incluidas

| Id / lib | Rol | Motivo |
|----------|-----|--------|
| `identity` | Control C0 | Techo de fidelidad y costo base (sin comprimir) |
| `truncate_chars` | Baseline producto | Truncado ElMisio (1200 chars); barato y legible |
| `pruning` | Semantic pruning | Poda por relevancia; MiniLM cuando `backend=library` |
| `llmlingua2` | Prompt compression | Familia Pan 2024; PromptCompressor en VPS |
| `rerank` + cadenas | Reordenamiento | CrossEncoder (Nogueira) cuando library; decorator S5 |
| `summarization` | Resumen extractivo | Oraciones query-aware (`backend=offline`); DistilBART solo opcional |
| RAGAS | Observer | Métricas reference-free post-hoc |
| sentence-transformers | Apoyo | Rerank/pruning; no reindexa FAISS de producto |

## Combinaciones congeladas (terna típica de compare)

Hasta 3 por turno, siempre sobre el **mismo** C_ret S4:

1. `identity` (control) **o** sustituir por `truncate_chars` en UX si se prioriza latencia
2. `truncate_chars`
3. `pruning` **o** `rerank_then_summarization` / `llmlingua2` según brazo de campaña

La política S4 (soft-route duro + filtro rivales) es **común** a todas: no es una técnica S5.

## Descartadas (con motivo)

| Candidata | Motivo de descarte |
|-----------|-------------------|
| xRAG / ICAE | Requieren acceso al modelo generador (caja negra Gemini/Groq) |
| Orquestadores (LlamaIndex, DSPy, AutoRAG) | Relevados; no se implementan como runtime de tesis |
| LongLLMLingua como method_id aparte | Cubierto por familia LLMLingua; sin param distinto aún |
| RAPTOR como paso S5 | Es índice S3; no confundir con summarization |

## Backends en VPS

- Preferir `backend=library` para **rerank** y **pruning**.
- **`summarization`**: default oficial `backend=offline` (extractivo query-aware). Veredicto C-RS: solo con resumen extractivo. DistilBART (`backend=library`) quedó descartado para campaña ES por degeneración empírica; se conserva como experimento lateral.
- Flag `TESIS_S5_REQUIRE_LIBRARY=1` (opcional en lab) evita celebrar proxies offline como SOTA en rerank/pruning/llmlingua2 — **no** aplica a summarization C3.
- Soft-route: `TESIS_S4_HARD_SOFT_ROUTE=1`, `TESIS_S4_FINAL_K_FOCUSED=4`, `TESIS_S4_RIVAL_FILTER=1`.
