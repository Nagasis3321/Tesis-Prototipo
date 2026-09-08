# ru2024ragchecker — RAGChecker: A Fine-grained Framework for Diagnosing Retrieval-Augmented Generation

## Trabajo similar a

| Referencia existente | Por qué es similar (2–3 oraciones) | Diferencia clave |
|----------------------|------------------------------------|------------------|
| `es2024ragas` | Ambos son frameworks de **evaluación automática de sistemas RAG**: miden dimensiones como relevancia del contexto, fidelidad/groundedness y calidad de respuesta sin depender solo de un Likert humano. En §5.5 del AnteProyecto fortalecen la metrología al comparar baseline vs estrategias de reducción de tokens. | **RAGAS** popularizó métricas RAG prácticas (faithfulness, answer relevance, context precision/recall). **RAGChecker** (NeurIPS 2024 D&B, Amazon) enfatiza un **diagnóstico fine-grained** de errores de retrieval y generación, con suite/repositorio propio (`amazon-science/RAGChecker`), útil como gemelo de evaluación. |

---

## 1. Identificación y cómo verificar que existe

| Campo | Valor |
|-------|-------|
| **Key BibTeX** | `ru2024ragchecker` |
| **Título** | RAGChecker: A Fine-grained Framework for Diagnosing Retrieval-Augmented Generation |
| **Autores** | Ver lista completa en arXiv:2408.08067 (Ru et al. / Amazon Science; confirmar en el PDF) |
| **Año** | 2024 |
| **Venue** | NeurIPS 2024 Datasets & Benchmarks Track |
| **arXiv** | [https://arxiv.org/abs/2408.08067](https://arxiv.org/abs/2408.08067) (arXiv:2408.08067) |
| **Código** | [https://github.com/amazon-science/RAGChecker](https://github.com/amazon-science/RAGChecker) |

### Checklist de verificación

1. Abrir arXiv `2408.08067` y confirmar título RAGChecker.
2. Verificar track **NeurIPS 2024 Datasets & Benchmarks** (proceedings / OpenReview NeurIPS).
3. Confirmar que es framework de **diagnóstico/evaluación RAG**, no un nuevo retriever.
4. Revisar el README de `amazon-science/RAGChecker` como evidencia de artefacto (la cita es el paper).
5. No confundir con RAGAS (`es2024ragas`) ni ARES (`saadfalcon2024ares`).

### Peer-reviewed vs preprint

**Peer-reviewed** (NeurIPS 2024 D&B; confirmar en la página del paper).

**Confianza documental:** Alta tras checklist.

---

## 2. Qué es (definición precisa)

### Qué ES

**RAGChecker** es un **framework fine-grained** para evaluar y **diagnosticar** pipelines RAG: no solo un score global, sino señales que ayudan a localizar si el fallo viene del **retrieval**, de la **utilización del contexto** o de la **generación**. Incluye métricas, protocolos y recursos asociados al repositorio Amazon Science.

En ElMisio, sirve para argumentar que la evaluación de estrategias de reducción debe ser **diagnóstica**: comprimir tokens puede dañar la evidencia recuperada o la fidelidad de la respuesta de modos distintos.

### Qué NO es

- **No** es RAGAS (`es2024ragas`): es el **gemelo** de evaluación, no el mismo software/paper.
- **No** es una estrategia de reducción de tokens.
- **No** sustituye evaluación humana Likert en dominio administrativo.
- **No** es BERTScore: BERTScore mira similitud hipótesis–referencia; RAGChecker mira el stack RAG.
- **No** garantiza por sí solo legalidad de la respuesta de un trámite.

---

## 3. Conceptos previos necesarios

| Concepto | Definición operativa |
|----------|----------------------|
| **Evaluación RAG** | Medir retrieval + grounded generation, no solo fluency. |
| **Faithfulness / groundedness** | La respuesta se sostiene en el contexto. |
| **Context relevance** | Los chunks traídos sirven a la pregunta. |
| **Answer relevance** | La respuesta atiende la pregunta del usuario. |
| **Error diagnosis** | Separar fallos de índice vs fallos de LLM. |
| **Juez LLM** | Usar un modelo para puntuar (con sesgos posibles). |
| **Overhead de calidad** | Cómo la reducción afecta las métricas. |
| **RAGAS / ARES** | Otros frameworks del mapa (§5.5). |
| **Gold labels** | Algunas métricas necesitan referencias; otras no. |
| **Trámites sensibles** | Un falso “OK” automático no basta. |

---

## 4. Explicación detallada del trabajo

### Problema

Los sistemas RAG fallan de formas heterogéneas. Un único score oculta si hay que mejorar FAISS, el chunking, el prompt o el LLM.

### Aporte RAGChecker

Proponer un marco **fino** de diagnóstico alineado a componentes del pipeline, con benchmarks/herramientas asociadas, para investigadores y practicantes.

### Por qué entra a una tesis de reducción de tokens

Al comprimir contexto:

- puede caer la *context precision* (se pierde evidencia),
- puede caer la *faithfulness* (el LLM inventa para “rellenar”),
- o ambas.

RAGChecker (con RAGAS/ARES) permite **atribuir** el daño.

---

## 5. Dónde incluirlo exactamente en el AnteProyecto

### Sección de `main.tex` (prioridad)

**§5.5 Evaluación** — como **trabajo similar / paralelo** a `es2024ragas` (y en diálogo con ARES/BERTScore/Likert).

### Qué complementa

Refuerza la sección metrológica. No reemplaza Likert (`likert1932technique`).

### Texto sugerido (citar como trabajo similar)

```latex
La evaluación automática del pipeline RAG se apoya en frameworks como RAGAS \cite{es2024ragas}.
Como trabajo similar, RAGChecker \cite{ru2024ragchecker} propone un marco de diagnóstico \emph{fine-grained} para localizar fallos de recuperación y de generación, lo que resulta especialmente útil al comparar el baseline con estrategias de reducción de tokens.
En ElMisio, estas métricas se triangulan con juicios humanos en escala Likert y, cuando corresponda, con similitud semántica de respuestas \cite{zhang2020bertscore}, reportando siempre el presupuesto de tokens asociado.
```

### Refs existentes relacionadas

`es2024ragas`, `saadfalcon2024ares`, `zhang2020bertscore`, `likert1932technique`.

---

## 6. Función que cumple

1. Gemelo NeurIPS D&B de evaluación RAG junto a RAGAS.
2. Enfatizar **diagnóstico**, no solo ranking de sistemas.
3. Fortalecer §5.5 frente a “solo medimos tokens”.
4. Cumplir inclusión de trabajos similares del director.

---

## 7. Relación con ElMisio y reducción de tokens

Protocolo sugerido:

1. Armar set de preguntas de trámites de Misiones.
2. Correr baseline RAG (FAISS + LLM).
3. Correr variantes con pruning / summarization / compresión.
4. Medir tokens + RAGAS + (opcional) RAGChecker + Likert en muestra.
5. Analizar si la compresión daña retrieval aparente o generación.

**~45k tokens:** la evaluación no reduce el corpus; valida que las políticas de reducción no rompan requisitos críticos.

---

## 8. Matices, riesgos y decisión

### Decisión recomendada

**Incluir como trabajo similar** a RAGAS en §5.5 (duplicación bibliográfica recomendada por el director).

### Confianza

**Alta.**

### Matices y riesgos

| Riesgo | Detalle para el AnteProyecto |
|--------|------------------------------|
| Duplicar métricas sin plan | Definir qué framework se *implementa* vs se *cita*. |
| Sesgo del juez LLM | Declarar modelo juez y límites. |
| Idioma español | Validar comportamiento en textos administrativos ES. |
| Confundir repo con paper | Citar arXiv/NeurIPS; GitHub es artefacto. |
| Exceso de herramientas | RAGAS + RAGChecker + ARES + BERTScore: priorizar 2 automáticas + Likert. |

### Frase de cierre

> Usar `ru2024ragchecker` para decir: “RAGChecker es el gemelo diagnóstico de RAGAS; lo citamos como trabajo similar en §5.5”.
