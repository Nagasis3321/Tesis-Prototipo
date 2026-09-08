# Ejecución de tesis — capa de conocimiento (C1 → C2)

Punto de entrada. **No reemplaza** [`../Anteproyecto/`](../Anteproyecto/). El PDF sigue siendo canónico.

Empezá por el glosario: [`00-glosario-pipeline.md`](00-glosario-pipeline.md) (S1–S7, C3, C4, C6).

## Cómo leerlo

| Orden | Carpeta | Para qué |
|-------|---------|----------|
| 1 | [`C1-marco/`](C1-marco/) | Núcleo 12 + **catálogo de 221 citas** (papers, repos, libs, tesis). xRAG ≠ re-ranking. |
| 2 | [`C2-frameworks/`](C2-frameworks/) | Tabla inclusión/descarte + lista corta C7. |
| 3 | [`tecnicas-y-combinaciones/`](tecnicas-y-combinaciones/) | Familias S5, cadenas YAML vs compare paralelo. |
| 3b | [`Combinaciones tecnicas Reduccion de tokens/`](Combinaciones%20tecnicas%20Reduccion%20de%20tokens/) | **16 combinaciones** (general + carpeta por receta + shared). |
| 4 | [`evaluacion/`](evaluacion/) | Inventario RAGAS/ARES, JSONL por corrida, alertas. **No es C5.** |

Índice machine-readable: [`indice.yaml`](indice.yaml).

## Estado respecto al cronograma (2026-08-15)

- **C1** `en_progreso`: mapa de relevancia ampliado (221 ids en `C1-marco/catalogo.yaml`); faltan fichas de papers ya citados (LLMLingua-1, RECOMP, RAGAS, LongRAG, Humeau). Ver [`C1-marco/huecos-bibliografia.md`](C1-marco/huecos-bibliografia.md).
- **C2** base lista (tabla + lista corta); el hito oficial no se cierra hasta contrastar con C1 y firmar inclusión/descarte.
- **C3** sigue pendiente: esta capa *mapea* familias→puerto; no decide el set final ElMisio.
- **C5** no se abre: `evaluacion/proxima-oleada.md` son las preguntas del próximo agente.

## Lista corta C7 (propuesta, no firmada)

1. LLMLingua-2  
2. LangChain Context Compressors  
3. Cross-encoder BERT  
4. BART summarization  
5. RAGAS (Observer)  
6. sentence-transformers (apoyo, no reindexar FAISS)

Orquestadores (LlamaIndex, DSPy, AutoRAG): **relevar, no implementar**.
