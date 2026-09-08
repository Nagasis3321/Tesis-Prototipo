# xu2024retrievalmeets — Retrieval meets Long Context Large Language Models

## Trabajo similar a

| Referencia existente | Por qué es similar (2–3 oraciones) | Diferencia clave |
|----------------------|------------------------------------|------------------|
| `long2023longrag` / `jiang2024longrag` | Todos estudian el cruce entre **RAG** y **contextos largos** en LLMs: ¿conviene recuperar pasajes, alargar la ventana, o combinar ambos? En §5.4 LongRAG del AnteProyecto, refuerzan que “meter más contexto” y “recuperar mejor” son líneas comparables, no sinónimos. | LongRAG (Jiang et al. / variantes del map) enfatiza diseños RAG para evidencias largas; **Xu et al. (NVIDIA, ICLR 2024)** compara empíricamente **retrieval vs long-context LLMs** (y combinaciones) en un estudio sistemático de trade-offs de calidad/costo, útil como gemelo de debate. |

---

## 1. Identificación y cómo verificar que existe

| Campo | Valor |
|-------|-------|
| **Key BibTeX** | `xu2024retrievalmeets` |
| **Título** | Retrieval meets Long Context Large Language Models |
| **Autores** | Peng Xu, Wei Ping, Xianchao Wu, Lawrence McAfee, Chen Zhu, Zihan Liu, Sandeep Subramanian, Evelina Bakhturina, Mohammad Shoeybi, Bryan Catanzaro (NVIDIA; verificar lista exacta en el PDF) |
| **Año** | 2024 |
| **Venue** | ICLR 2024 |
| **arXiv** | [https://arxiv.org/abs/2310.03025](https://arxiv.org/abs/2310.03025) (arXiv:2310.03025) |
| **OpenReview** | Buscar el título en OpenReview ICLR 2024 (confirmar aceptación) |

### Checklist de verificación

1. Abrir arXiv `2310.03025` y confirmar el título exacto.
2. Verificar venue **ICLR 2024** (OpenReview / proceedings).
3. Confirmar que el paper compara **retrieval-augmented** vs **long-context** LLMs (NVIDIA).
4. Distinguir de `jiang2024longrag` / `long2023longrag` (no son el mismo trabajo).
5. Registrar key `xu2024retrievalmeets` sin colisionar con otras keys `xu2024*`.

### Peer-reviewed vs preprint

**Peer-reviewed.** ICLR 2024 (verificar en OpenReview).

**Confianza documental:** Alta tras checklist OpenReview.

---

## 2. Qué es (definición precisa)

### Qué ES

**Retrieval meets Long Context Large Language Models** es un estudio que analiza cómo se relacionan dos estrategias para dar más conocimiento a un LLM:

1. **Recuperar** pasajes relevantes (RAG / retrieval),
2. **Usar ventanas de contexto largas** (long-context LLMs),

y qué ocurre al **combinarlas**. El mensaje central para la tesis: retrieval y long context no son mutuamente excluyentes; hay trade-offs de precisión, latencia y costo.

### Qué NO es

- **No** es el paper LongRAG de Jiang et al. (`jiang2024longrag`): es un **gemelo temático**.
- **No** es una librería FAISS ni un tutorial LangChain.
- **No** es por sí solo un compresor tipo LLMLingua.
- **No** afirma que long context “mata” a RAG o viceversa sin matices: el valor está en la **comparación**.
- **No** resuelve alucinaciones administrativas sin datos oficiales bien indexados.

---

## 3. Conceptos previos necesarios

| Concepto | Definición operativa |
|----------|----------------------|
| **RAG** | Recuperar evidencia externa e inyectarla al prompt (`lewis2020retrieval`). |
| **Long-context LLM** | Modelo con ventana extendida (decenas/cientos de k tokens). |
| **Costo de atención** | Contexto más largo → más cómputo/latencia/€. |
| **Recall vs precisión de evidencia** | Traer de más ensucia; traer de menos omite. |
| **Lost in the middle** | Uso degradado de evidencia central (`liu2024lost`). |
| **Top-k retrieval** | Cuántos chunks se pasan al LLM. |
| **Chunking** | Partir documentos antes de indexar. |
| **Trade-off calidad–costo** | Eje de la tesis de reducción de tokens. |
| **LongRAG (línea)** | Diseños RAG orientados a evidencias/documentos largos. |
| **Baseline “todo el PDF”** | Alternativa ingenua que ElMisio no puede pagar a ~45k. |

---

## 4. Explicación detallada del trabajo

### Problema

Con LLMs de contexto largo, surge la pregunta ingenua: ¿sigue haciendo falta RAG? ¿Basta pegar el documento entero?

### Aporte del paper

Comparar setups donde:

- solo hay retrieval,
- solo hay long context,
- hay combinación,

y reportar cuándo retrieval sigue ganando (ruido, foco, costo) y cuándo el contexto largo ayuda.

### Lectura pedagógica para ElMisio

El corpus de trámites (~45k tokens) *cabe* en algunas ventanas modernas, pero:

1. Puede ser caro/lento en API.
2. Puede degradar atención (lost-in-the-middle).
3. Mezcla muchos trámites irrelevantes a la pregunta.

Por eso retrieval (FAISS) + eventual reducción sigue siendo el diseño del prototipo; Xu et al. aportan el **marco de debate** retrieval vs long context.

---

## 5. Dónde incluirlo exactamente en el AnteProyecto

### Sección de `main.tex` (prioridad)

**§5.4 LongRAG** — como **trabajo similar / paralelo** a `long2023longrag` / `jiang2024longrag`.

### Qué complementa

Refuerza la justificación de no sustituir RAG por “ventana infinita”. Dialoga con ALiBi/RoPE/Lost in the Middle en §5.2.

### Texto sugerido (citar como trabajo similar)

```latex
La línea LongRAG discute cómo combinar recuperación con evidencias o contextos extensos \cite{jiang2024longrag}.
Como trabajo similar, Xu et al. \cite{xu2024retrievalmeets} comparan de forma sistemática enfoques basados en retrieval frente a LLMs de contexto largo (y sus combinaciones), mostrando trade-offs de calidad y costo relevantes para el diseño de ChatBots documentales.
En ElMisio, esta literatura respalda mantener RAG con FAISS en lugar de inyectar de forma ingenua el corpus completo (~45k tokens), y motiva evaluar estrategias de reducción sobre el contexto recuperado.
```

### Refs existentes relacionadas

`jiang2024longrag`, `long2023longrag`, `lewis2020retrieval`, `liu2024lost`.

---

## 6. Función que cumple

1. Gemelo ICLR 2024 del debate RAG vs long context.
2. Evitar el argumento débil “como hay long context, RAG sobra”.
3. Anclar trade-offs de costo que la tesis mide empíricamente.
4. Cumplir duplicación de trabajos similares del director.

---

## 7. Relación con ElMisio y reducción de tokens

ElMisio ya elige **retrieval** (LangChain + FAISS). Xu et al. ayudan a:

- justificar esa elección frente a long context puro,
- explicar por qué aún así se reduce el top-k (pruning/summarization/compresión),
- reportar tokens y calidad como en un estudio de trade-offs.

**Reducción:** complementaria: primero recuperar menos/mejor; luego comprimir lo recuperado.

---

## 8. Matices, riesgos y decisión

### Decisión recomendada

**Incluir como trabajo similar** en §5.4 LongRAG (duplicación bibliográfica recomendada por el director).

### Confianza

**Alta** tras verificar OpenReview ICLR 2024.

### Matices y riesgos

| Riesgo | Detalle para el AnteProyecto |
|--------|------------------------------|
| Unificar mal con LongRAG | Citar como *similar*, no como el mismo paper. |
| Keys `long2023` vs `jiang2024` | Respetar la unificación que ya haga el proyecto. |
| Generalizar resultados NVIDIA | Los benchmarks del paper ≠ trámites de Misiones; transferir con cautela. |
| Ignorar costo API | El paper habla de trade-offs; el AnteProyecto debe medirlos. |
| Lista de autores | Copiar del PDF/arXiv al `.bib` con exactitud. |

### Frase de cierre

> Usar `xu2024retrievalmeets` para decir: “es el estudio ICLR gemelo del debate retrieval vs long context junto a LongRAG; lo citamos como trabajo similar en §5.4”.
