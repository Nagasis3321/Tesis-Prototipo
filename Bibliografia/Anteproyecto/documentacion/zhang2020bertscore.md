# zhang2020bertscore — BERTScore: Evaluating Text Generation with BERT

## 1. Identificación y cómo verificar que existe

| Campo | Valor |
|-------|-------|
| **Key BibTeX** | `zhang2020bertscore` |
| **Título** | BERTScore: Evaluating Text Generation with BERT |
| **Autores** | Tianyi Zhang, Varsha Kishore, Felix Wu, Kilian Q. Weinberger, Yoav Artzi |
| **Año** | 2020 |
| **Venue** | International Conference on Learning Representations (ICLR 2020) |
| **OpenReview** | [https://openreview.net/forum?id=SkeHuCVFDr](https://openreview.net/forum?id=SkeHuCVFDr) |
| **arXiv histórico** | Frecuentemente asociado a arXiv:1904.09675 (verificar en la página del paper) |

### Checklist de verificación

1. Abrir OpenReview `SkeHuCVFDr` y confirmar ICLR 2020.
2. Verificar título exacto y autores (Zhang et al.).
3. Confirmar que se trata de **métrica de evaluación de generación**, no de un modelo de QA.
4. Cruzar con `referencias_adicionales.bib`.
5. Opcional: revisar implementación de referencia (`bert-score` en Python) solo como nota de herramientas, sin confundirla con la cita académica.

### Peer-reviewed vs preprint

**Peer-reviewed.** ICLR 2020.

**Confianza documental:** Alta.

---

## 2. Qué es (definición precisa)

### Qué ES

BERTScore es una **métrica automática de evaluación de texto generado** que compara una hipótesis (texto generado) con una o más referencias usando **similitud coseno entre embeddings contextuales** (típicamente BERT u otros encoders). En lugar de exigir solapamiento exacto de n-gramas (como BLEU/ROUGE), empareja tokens por similitud semántica y agrega scores de precisión, recall y F1.

Es especialmente útil cuando dos redacciones distintas dicen lo mismo (paráfrasis), caso frecuente al evaluar respuestas de chatbots.

### Qué NO es

- **No** es un sistema RAG.
- **No** es BERTScore “de retrieval” (no mide si el chunk recuperado es correcto; mide similitud generación↔referencia).
- **No** sustituye métricas RAG específicas de faithfulness al contexto (RAGAS/ARES), porque una respuesta puede ser semánticamente parecida a la referencia y aun así no estar grounded en los pasajes, o viceversa.
- **No** es una estrategia de reducción de tokens.
- **No** garantiza calidad factual absoluta: embeddings pueden dar scores altos a textos fluidos semánticamente cercanos pero con un error crítico (p. ej. un plazo mal citado).

---

## 3. Conceptos previos necesarios

| Concepto | Definición operativa |
|----------|----------------------|
| **Métrica de generación** | Función que asigna un score a (hipótesis, referencia). |
| **BLEU / ROUGE** | Métricas clásicas por n-gramas; sensibles a forma superficial. |
| **Embedding contextual** | Vector de un token/palabra que depende del contexto (BERT). |
| **Similitud coseno** | Medida de alineación entre dos vectores. |
| **Precision / Recall / F1 en BERTScore** | Alineaciones token-level agregadas (qué tanto de la hipótesis está cubierta por la referencia y viceversa). |
| **Referencia (gold)** | Respuesta o texto considerado correcto para la comparación. |
| **Paráfrasis** | Misma semántica, distinta superficie; BERTScore suele ser más robusto que BLEU aquí. |
| **Correlación con humanos** | Criterio meta: si la métrica ordena sistemas como lo harían anotadores. |
| **Hallucination vs paráfrasis** | Un cambio mínimo (“30 días” vs “60 días”) puede ser semánticamente “cercano” pero crítico en trámites. |
| **Evaluación de overhead de calidad** | Cómo la compresión afecta la calidad medida. |
| **Idioma y modelo base** | BERTScore depende del encoder; en español conviene un modelo multilingüe/es adecuado. |

---

## 4. Explicación detallada del trabajo

### Problema que motiva BERTScore

Las métricas por solapamiento léxico castigan respuestas correctas con vocabulario distinto. En generación (traducción, paráfrasis, resumén, diálogo), eso desalinea la métrica del juicio humano.

### Mecánica (pedagógica)

1. Se obtienen representaciones contextuales de cada token en la hipótesis y en la referencia.
2. Se calculan similitudes entre tokens de ambos lados.
3. Se construye un matching greedy (o esquema equivalente del paper) para precision y recall.
4. Se reporta F1 (y a menudo una versión con línea base / importancia de tokens).

### Por qué aparece en un AnteProyecto de RAG + reducción de tokens

Cuando se comprime el contexto, la respuesta del LLM puede:

- conservar el significado (paráfrasis aceptable) → BERTScore alto,
- degradarse levemente en estilo pero no en contenido → BERTScore aún útil,
- cambiar un hecho puntual → BERTScore podría no castigar lo suficiente.

Por eso BERTScore es un **complemento**, no el juez único, en la comparación baseline vs estrategias de reducción.

### Posición relativa frente a RAGAS/ARES

| Herramienta | ¿Necesita referencia gold? | ¿Mira el contexto recuperado? |
|-------------|----------------------------|-------------------------------|
| BERTScore | Sí (típicamente) | No directamente |
| RAGAS faithfulness | No necesariamente gold de respuesta | Sí (contexto) |
| ARES | Depende del setup; enfatiza jueces y labels | Sí (dimensiones RAG) |
| Likert humano | Rúbrica | Puede incluir ambos |

El AnteProyecto gana triangulando: **tokens + RAGAS/ARES + BERTScore + Likert**.

---

## 5. Dónde incluirlo exactamente en el AnteProyecto

### Sección de `main.tex` (prioridad)

1. **Evaluación cuantitativa / overhead de calidad** (junto a §5.5).
2. **§6 Metodología** — métricas de la capa de generación.
3. Eventualmente en **comparación de resultados esperados** al definir cómo se contrastan respuestas comprimidas vs baseline.

### Qué complementa

Complementa `es2024ragas` y `saadfalcon2024ares` (evaluación RAG) y `likert1932technique` (humana). No compite con `jiang2023llmlingua`; mide el **efecto** de esas estrategias sobre el texto de salida.

### Texto sugerido

```latex
Para complementar las métricas orientadas a RAG, se contempla BERTScore \cite{zhang2020bertscore}, que estima similitud semántica entre la respuesta generada y una referencia mediante embeddings contextuales, superando en robustez a solapamientos estrictos de n-gramas.
Esta métrica resulta útil para cuantificar degradaciones sutiles de calidad cuando se aplican estrategias de reducción de tokens, en conjunto con RAGAS \cite{es2024ragas} y juicios humanos en escala Likert \cite{likert1932technique}.
Su uso debe interpretarse con cautela en dominios administrativos, donde un error factual localizado puede ser semánticamente ``cercano'' pero operacionalmente crítico.
```

### Refs existentes relacionadas

`es2024ragas`, `likert1932technique`.

---

## 6. Función que cumple

1. Proveer una **métrica semántica clásica y citables** (ICLR) para la capa de generación.
2. Cubrir el caso de **paráfrasis válidas** tras compresión/summarization.
3. Fortalecer la sección de **overhead de calidad**: no solo cuánto se ahorra, sino cuánto se parece la respuesta a la esperada.
4. Servir de puente pedagógico entre NLP clásico de evaluación y el stack RAG moderno.

---

## 7. Relación con ElMisio y reducción de tokens

En ElMisio, las respuestas ideales son cortas, instructivas y fieles al PDF del trámite. Tras Semantic Pruning o LLMLingua-2, el generador puede:

- reformular el mismo procedimiento (aceptable),
- omitir un requisito (inaceptable),
- mezclar dos trámites (inaceptable).

**Protocolo práctico:**

1. Crear N preguntas con respuesta de referencia (elaborada por el autor / validada).
2. Generar respuestas con cada estrategia a igual presupuesto de tokens o a presupuestos distintos reportados.
3. Calcular BERTScore (modelo multilingüe).
4. Contrastar con faithfulness RAGAS: si BERTScore alto y faithfulness bajo, sospechar “suena bien pero no está grounded”.
5. Revisar manualmente los peores casos (trámites sensibles).

**Relación con ~45k tokens:** indirecta. BERTScore evalúa salidas; el volumen del corpus afecta cuánto contexto se recupera/comprime antes de generar.

---

## 8. Matices, riesgos y decisión

### Decisión recomendada

**Incluir** como métrica complementaria (no como eje único).

### Confianza

**Alta**.

### Matices y riesgos

| Riesgo | Detalle para el AnteProyecto |
|--------|------------------------------|
| Insensibilidad a errores críticos locales | Un dígito/fecha pueden no derrumbar el score; combinar con checks factuales o rúbricas. |
| Dependencia del encoder | Declarar qué modelo BERT/XLM-R se usará. |
| Necesidad de referencias | Construir gold cuesta tiempo; acotar el set de evaluación. |
| No mide tokens | Reportar BERTScore **junto** a tokens y latencia, nunca solo. |
| Solapamiento conceptual con embeddings de retrieval | Dejar explícito que es métrica de *generación*, no de *retrieval*. |
| Idioma | Preferir variantes multilingües; validar en español administrativo. |

### Opcional vs incluir

Volvería **Opcional** solo si el AnteProyecto adopta exclusivamente métricas RAG (RAGAS/ARES) + Likert y declara que no habrá respuestas gold. Aun así, una mención breve sigue siendo académica y barata.

### Frase de cierre

> Usar `zhang2020bertscore` para decir: “además de métricas RAG, mediremos similitud semántica de la respuesta frente a referencias, sabiendo que en trámites hay que vigilar errores factuales puntuales”.
