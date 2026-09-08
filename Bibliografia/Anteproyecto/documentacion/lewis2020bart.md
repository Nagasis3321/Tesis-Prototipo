# lewis2020bart — BART: Denoising Sequence-to-Sequence Pre-training for Natural Language Generation, Translation, and Comprehension

## Trabajo similar a

| Referencia existente | Por qué es similar (2–3 oraciones) | Diferencia clave |
|----------------------|------------------------------------|------------------|
| `goyal2020unified` (uso actual en `main.tex` para Summarization) | Ambos pueden aparecer cerca de **generación de texto** y tareas seq2seq. En el AnteProyecto, la sección de **Summarization** como estrategia de reducción necesita un ancla de resumen abstractivo; BART es el candidato canónico. | **BART** es el modelo seq2seq denoising ampliamente usado para **resumen abstractivo**. `goyal2020unified` (Dialogue Response Ranking / Unified Dialogue) es un trabajo de **diálogo**, no la referencia correcta de summarization: citarlo como “el paper de resumen” es un **desajuste bibliográfico** que esta ficha corrige. |

---

## 1. Identificación y cómo verificar que existe

| Campo | Valor |
|-------|-------|
| **Key BibTeX** | `lewis2020bart` |
| **Título** | BART: Denoising Sequence-to-Sequence Pre-training for Natural Language Generation, Translation, and Comprehension |
| **Autores** | Mike Lewis, Yinhan Liu, Naman Goyal, Marjan Ghazvininejad, Abdelrahman Mohamed, Omer Levy, Veselin Stoyanov, Luke Zettlemoyer |
| **Año** | 2020 |
| **Venue** | ACL 2020 |
| **ACL Anthology** | [https://aclanthology.org/2020.acl-main.703/](https://aclanthology.org/2020.acl-main.703/) |
| **DOI** | [10.18653/v1/2020.acl-main.703](https://doi.org/10.18653/v1/2020.acl-main.703) |

### Checklist de verificación

1. Abrir ACL `2020.acl-main.703` y confirmar título BART y autores (Lewis et al.).
2. Verificar DOI `10.18653/v1/2020.acl-main.703`.
3. Confirmar que el paper propone **preentrenamiento denoising encoder–decoder**, con resultados fuertes en **summarization** (p. ej. CNN/DailyMail, XSum en el paper).
4. Contrastar en `main.tex` el bullet de Summarization: hoy puede citar `goyal2020unified` de forma incorrecta.
5. No confundir con `lewis2020retrieval` (RAG): mismo primer autor/año, **paper distinto**.

### Peer-reviewed vs preprint

**Peer-reviewed.** ACL 2020.

**Confianza documental:** Alta.

---

## 2. Qué es (definición precisa)

### Qué ES

**BART** (*Bidirectional and Auto-Regressive Transformers*) es un modelo **sequence-to-sequence** preentrenado con un objetivo de **denoising**: se corrompe el texto de entrada (máscaras, permutaciones, etc.) y el decoder reconstruye el original. Tras el preentrenamiento, se fine-tunea en tareas de generación, en particular **resumen abstractivo**, traducción y comprensión.

En el AnteProyecto, BART es la referencia correcta para la estrategia de **Summarization** como reducción de tokens: comprimir fragmentos recuperados en un resumen más corto antes de inyectarlos al LLM.

### Qué NO es

- **No** es `goyal2020unified`: no usar Goyal como “paper de summarization”.
- **No** es RAG (`lewis2020retrieval`): BART es el backbone seq2seq; RAG es retrieval-augmented generation.
- **No** es un compresor tipo LLMLingua (eliminación de tokens del prompt con un LM pequeño): BART **reescribe** (abstractive).
- **No** es solo extractive summarization (oración-oración); BART genera texto nuevo.
- **No** sustituye métricas RAG: un resumen bueno puede aún omitir un requisito legal crítico.

---

## 3. Conceptos previos necesarios

| Concepto | Definición operativa |
|----------|----------------------|
| **Seq2seq (encoder–decoder)** | Codifica la entrada y genera la salida token a token. |
| **Denoising pre-training** | Entrenar reconstruyendo entradas corruptas. |
| **Resumen extractivo vs abstractivo** | Copiar oraciones vs parafrasear/comprimir semánticamente. |
| **CNN/DailyMail, XSum** | Benchmarks clásicos de summarization. |
| **Reducción de tokens vía resumen** | Menos tokens de contexto al LLM a cambio de posible pérdida de detalle. |
| **RAG + summarize** | Recuperar chunks → resumir → generar respuesta final. |
| **Fidelidad / hallucination en resúmenes** | Riesgo alto en dominio administrativo. |
| **ROUGE / BERTScore** | Métricas de solapamiento/similitud para resúmenes. |
| **Diálogo vs summarization** | Por qué Goyal no ancla esta sección. |
| **Presupuesto de tokens** | El resumen es una *política* de compresión con hiperparámetro de longitud. |

---

## 4. Explicación detallada del trabajo

### Problema

Los Transformers encoder-only (BERT) y decoder-only (GPT) no cubrían igual de bien todas las tareas de generación condicional. Hacía falta un preentrenamiento seq2seq flexible.

### Idea BART

Combinar:

- **Encoder bidireccional** (como BERT) sobre texto corrupto,
- **Decoder autorregresivo** (como GPT) que genera el texto limpio.

Luego fine-tuning en summarization produce resúmenes abstractivos de alta calidad en benchmarks.

### Corrección editorial respecto a `goyal2020unified`

| Uso incorrecto en borrador | Uso correcto |
|----------------------------|--------------|
| Citar Goyal en §5.4 Summarization | Citar **BART** (`lewis2020bart`) o family (PEGASUS, etc.) |
| Tratar Goyal como compresión | Reservar Goyal solo si se discute diálogo/ranking de respuestas |

### Mecánica en un pipeline ElMisio (pedagógica)

1. FAISS recupera top-k pasajes del trámite.
2. Un módulo BART (o API de resumen) comprime esos pasajes a N tokens.
3. El LLM final responde con el resumen como contexto.
4. Se mide: tokens ahorrados vs fidelidad (RAGAS) y utilidad (Likert).

---

## 5. Dónde incluirlo exactamente en el AnteProyecto

### Sección de `main.tex` (prioridad)

**§5.4 Summarization** — como **par correcto** / trabajo que **reemplaza o corrige** el uso de `goyal2020unified` para resumen abstractivo. Se presenta explícitamente como ancla de summarization (y, si se mantiene Goyal, como contraste: diálogo ≠ resumen).

### Qué complementa

Complementa estrategias de reducción (`jiang2023llmlingua`, pruning semántico). Dialoga con evaluación (`es2024ragas`, `zhang2020bertscore`).

### Texto sugerido (citar como trabajo similar / corrección)

```latex
Como estrategia de reducción, la \emph{summarization} abstractiva comprime los pasajes recuperados antes de enviarlos al LLM.
Para fundamentar esta línea se adopta BART \cite{lewis2020bart} ---trabajo de referencia en preentrenamiento seq2seq y resumen abstractivo--- en lugar de basar la sección en \cite{goyal2020unified}, que corresponde a un enfoque de diálogo y no al marco canónico de summarization.
Así, BART se cita como el par bibliográfico adecuado para la técnica de resumen, en paralelo a las demás estrategias de reducción evaluadas en ElMisio.
```

### Refs existentes relacionadas

`goyal2020unified` (corregir rol), `lewis2020retrieval` (no confundir), métricas de generación.

---

## 6. Función que cumple

1. **Corregir** la ancla bibliográfica de Summarization.
2. Dar un paper ACL sólido y verificable para §5.4.
3. Explicar abstractive summarization como política de reducción.
4. Separar Lewis-BART de Lewis-RAG en la mente del estudiante.
5. Cumplir inclusión de trabajo similar/par correcto pedida por el director.

---

## 7. Relación con ElMisio y reducción de tokens

Corpus ~45k tokens: no se mete entero al LLM; RAG selecciona; **summarization** puede reducir aún más el top-k.

**Riesgos en trámites:**

- Omitir plazos, aranceles o requisitos.
- Mezclar dos procedimientos en un resumen demasiado agresivo.
- Generar formulaciones fluidas pero no literales al PDF (alucinación abstractiva).

**Protocolo:** fijar longitud máxima del resumen; evaluar faithfulness; revisar manualmente trámites sensibles.

---

## 8. Matices, riesgos y decisión

### Decisión recomendada

**Incluir como trabajo similar / par correcto** de Summarization; **desplazar** `goyal2020unified` fuera de esa función (duplicación/corrección bibliográfica recomendada).

### Confianza

**Alta.**

### Matices y riesgos

| Riesgo | Detalle para el AnteProyecto |
|--------|------------------------------|
| Confundir BART con RAG | Keys distintas: `lewis2020bart` vs `lewis2020retrieval`. |
| Dejar Goyal en summarization | Corregir `main.tex`. |
| Abstractive ≠ fiel | Exigir métricas de fidelidad, no solo ROUGE. |
| Idioma | BART base es inglés; en español usar variante multilingüe o API, y declararlo. |
| Costo del módulo de resumen | Añade latencia; reportar overhead. |

### Frase de cierre

> Usar `lewis2020bart` para decir: “BART es el ancla correcta de summarization abstractiva; Goyal no lo es — lo citamos como par/corrección en §5.4”.
