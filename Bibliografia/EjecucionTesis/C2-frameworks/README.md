# C2 — Relevamiento de bibliotecas y frameworks

Autor conceptual: Isaac.  
Fecha: 2026-08-15.  
Hito: **C2 base** (objetivo específico 2 del anteproyecto). **No cierra el hito solo**: falta el resto del paquete C2 si el seguimiento lo exige; este folder cubre la **tabla de inclusión/descarte** que faltaba.

## Qué es esto

Identificar, seleccionar y justificar **bibliotecas/herramientas** aplicables o adaptables a ElMisio, con razones de inclusión o descarte. No es el documento de **técnicas** (eso es C3: familias S5 → puerto). Acá se decide *qué paquete Python se enchufa* (o se deja fuera).

Canon del anteproyecto: el PDF enfatiza frameworks; `shared/anteproyecto/stack-y-tecnologias.md` lista LangChain, Groq/OpenAI, FAISS y RAGAS como stack, y AutoRAG / LlamaIndex / DSPy / Context Compressors como **estado del arte a relevar** (`pendiente_confirmacion`). El PDF **no promete** instalar `llama-index`, ni reescribir `process_chain`.

## Criterios de este caso (no negociables)

| Restricción | Consecuencia para C2 |
|-------------|----------------------|
| Prototipo Python 3.11+, Adapter + registry | Una lib entra si se traduce a un puerto (`ContextReducer`, `Reranker`, `Observer`, `RetrievalRouter`, orquestador) **sin** editar S1 ni S6. |
| ElMisio ya en producción institucional | No se reescribe `process_chain`. FAISS + híbrido BM25 quedan; el experimento se monta **encima**. |
| Groq / OpenAI = API caja negra | Se descartan (o se matizan) libs que exigen pesos del LLM target, KV-cache interno o fine-tune del generador. |
| Extra `pyproject.toml` | Ya hay ganchos: `llmlingua`, `langchain` (`langchain-core`), `ragas`. No implica que el PDF “instale” orquestadores enteros. |

Glosario S1–S7: [`../00-glosario-pipeline.md`](../00-glosario-pipeline.md). Receta de adopción: [`prototipo/docs/receta-adopcion-biblioteca.md`](../../../prototipo/docs/receta-adopcion-biblioteca.md).

## Contenido de esta carpeta

| Archivo | Rol |
|---------|-----|
| [`TABLA_INCLUSION_DESCARTE.md`](TABLA_INCLUSION_DESCARTE.md) | Una ficha por herramienta, columnas obligatorias, URLs verificadas. |
| [`lista-corta-candidatos.md`](lista-corta-candidatos.md) | 6 ítems que **sí** se implementarían en C7, ordenados. |
| [`fuentes.md`](fuentes.md) | Docs oficiales usadas. Preprints marcados. |
| [`catalogo-software.yaml`](catalogo-software.yaml) | 65 ítems reales (repos/libs/SDK/benchmarks) con URL verificada HEAD 200, pip y encaje S3–S7. |

## Leyenda de decisión

- **Incluir experimento** — Adapter + `registry.register` en C7; YAML `method_id`.
- **Relevar no implementar** — Queda en el marco (el PDF los cita); no se instala como orquestador del prototipo.
- **Descartar** — Incompatible con caja negra o con no tocar S1/S6.
- **Incluir con matiz** — Se usa o se mantiene, pero **no** se sustituye ElMisio ni se reindexa S3/S4.

Ninguna fila de “Relevar” se interpreta como compromiso de `pip install` en el prototipo.
