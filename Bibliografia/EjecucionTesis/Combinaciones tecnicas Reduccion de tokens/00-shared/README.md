# Shared: lo que se programa una vez

Este apartado existe para **no repetir trabajo** al implementar varias combinaciones.

Una combinación no es un programa nuevo. Es un **orden de llamadas** a técnicas que ya están (o deberían estar) en el catálogo `prototipo/compression/catalog/methods.yaml`. El cableado común —chunks, pregunta, YAML, compare ≤3— se escribe **una sola vez**.

| Pieza | Archivo | Qué cubre |
|-------|---------|-----------|
| Contrato del pipeline | [pipeline-comun.md](pipeline-comun.md) | `CandidateSet`, decorator, secuencia YAML, compare paralelo, C6 |
| Re-ranking | [tecnica-rerank.md](tecnica-rerank.md) | Cómo elige *cuáles* documentos sobreviven |
| Truncado | [tecnica-truncate.md](tecnica-truncate.md) | Cómo corta caracteres a ciegas (baseline ElMisio) |
| Pruning | [tecnica-pruning.md](tecnica-pruning.md) | Cómo borra frases poco informativas sin reescribir |
| LLMLingua-2 | [tecnica-llmlingua2.md](tecnica-llmlingua2.md) | Cómo borra *tokens* mirando la pregunta |
| Summarization | [tecnica-summarization.md](tecnica-summarization.md) | Cómo resume (extractivo vs abstractivo) |
| Matriz de reuso | [matriz-reuso.md](matriz-reuso.md) | Qué combinación reusa qué; orden de implementación |

Las 16 carpetas hermanas **no** vuelven a explicar BPE, Groq ni FAISS. Enlazan acá y cuentan solo cómo *se componen* las piezas.

```mermaid
flowchart LR
  subgraph una_vez ["Se programa una vez"]
    CAT[Catálogo methods.yaml]
    DEC[TechniqueDecorator]
    RUN[run_compression_sequence]
    CMP["compare ≤3 ramas"]
  end
  subgraph por_combo ["Por combinación: solo YAML"]
    Y[archivo sequences/nombre.yaml]
  end
  CAT --> DEC
  DEC --> RUN
  Y --> RUN
  RUN --> CMP
```

**Regla:** si dos combinaciones usan `rerank`, hay **un** `RerankTechnique`, no dos. Lo que cambia es `top_n` en el YAML.
