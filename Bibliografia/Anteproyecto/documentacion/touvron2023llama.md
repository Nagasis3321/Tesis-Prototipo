# touvron2023llama — LLaMA: Open and Efficient Foundation Language Models

## Trabajo similar a

| Referencia existente | Por qué es similar (2–3 oraciones) | Diferencia clave |
|----------------------|------------------------------------|------------------|
| `chowdhery2022palm` | Ambos son **foundation language models** de gran escala: preentrenamiento masivo, evaluación en benchmarks amplios y rol de “modelo base” para adaptaciones posteriores. En §5.1 refuerzan que el ChatBot se apoya en LLMs de propósito general, no en un clasificador ad hoc de trámites. | PaLM enfatiza **escala extrema** en un ecosistema cerrado (Google Pathways); **LLaMA** enfatiza **eficiencia y apertura de pesos/recetas** (modelos 7B–65B competitivos con menos parámetros), lo que acercó la experimentación académica/local al stack tipo ElMisio. |

---

## 1. Identificación y cómo verificar que existe

| Campo | Valor |
|-------|-------|
| **Key BibTeX** | `touvron2023llama` |
| **Título** | LLaMA: Open and Efficient Foundation Language Models |
| **Autores** | Hugo Touvron, Thibaut Lavril, Gautier Izacard, Xavier Martinet, Marie-Anne Lachaux, Timothée Lacroix, Baptiste Rozière, Naman Goyal, Eric Hambro, Faisal Azhar, Aurelien Rodriguez, Armand Joulin, Edouard Grave, Guillaume Lample |
| **Año** | 2023 |
| **Venue** | Preprint arXiv (Meta AI); referencia de foundation model ampliamente citada |
| **arXiv** | [https://arxiv.org/abs/2302.13971](https://arxiv.org/abs/2302.13971) (arXiv:2302.13971) |

### Nota sobre LLaMA 2

Existe **Llama 2** (Touvron et al., arXiv:2307.09288). Esta ficha usa **LLaMA original** (`2302.13971`) como pidió el listado. Si más adelante se migra a Llama 2, cambiar key/título y no mezclar ambas como si fueran el mismo paper.

### Checklist de verificación

1. Abrir arXiv `2302.13971` y confirmar título *LLaMA: Open and Efficient Foundation Language Models*.
2. Verificar autores (Touvron et al., Meta AI / FAIR).
3. Confirmar rangos de tamaño reportados (7B, 13B, 33B, 65B en el paper original).
4. Distinguir de Llama 2 (`2307.09288`) y de Code Llama / Llama 3 posteriores.
5. Registrar `touvron2023llama` en la bibliografía.

### Peer-reviewed vs preprint

**Preprint arXiv** (muy citado; impacto de facto como referencia de foundation model abierto).

**Confianza documental:** Alta (existencia y autoría); matiz: no es proceedings ACL/NeurIPS del título original.

---

## 2. Qué es (definición precisa)

### Qué ES

**LLaMA** es una familia de **foundation language models** “abiertos y eficientes”: el paper argumenta que, con datos cuidadosamente seleccionados y cómputo bien usado, modelos de **decenas de miles de millones** de parámetros pueden competir con modelos propietarios mucho mayores en benchmarks académicos. Publica detalles de arquitectura/entrenamiento y release de modelos para investigación.

Para el AnteProyecto, LLaMA ejemplifica el **LLM foundation** sobre el que se montan chatbots, RAG y —eventualmente— despliegues locales u open-weight.

### Qué NO es

- **No** es PaLM (`chowdhery2022palm`): es el **gemelo** de escala/foundation, no el mismo sistema.
- **No** es un paper de RAG ni de FAISS.
- **No** es una técnica de reducción de tokens (LLMLingua, xRAG, etc.).
- **No** es Llama 2: no citar `2302.13971` con claims exclusivos de Llama 2 (chat tuned, context 4k, etc.) sin verificar.
- **No** garantiza por sí solo groundedness en trámites de Misiones: hace falta RAG + datos oficiales.

---

## 3. Conceptos previos necesarios

| Concepto | Definición operativa |
|----------|----------------------|
| **Foundation model** | Modelo base preentrenado adaptable a muchas tareas. |
| **Open weights / research release** | Disponibilidad de checkpoints para experimentación (con licencias). |
| **Eficiencia de escala** | Buscar buen rendimiento con menos parámetros/cómputo. |
| **Decoder-only Transformer** | Arquitectura típica de LMs autorregresivos. |
| **Tokenizer de subpalabras** | Puente a §5.2 (`sennrich2016neural`, `kudo2018sentencepiece`). |
| **Few-shot / prompting** | Uso sin fine-tuning completo (`brown2020language`). |
| **RAG sobre LLaMA** | Recuperar pasajes e inyectarlos al contexto del LM. |
| **Inferencia local vs API** | LLaMA habilita narrativas de despliegue propio; ElMisio prototipa con API. |
| **Instrucción / chat tuning** | Etapa posterior (más propia de Llama 2/chat); no confundir. |
| **Presupuesto de tokens** | Misma lógica: contexto largo cuesta, independientemente del vendor. |

---

## 4. Explicación detallada del trabajo

### Problema

Los mejores LMs de 2022–2023 eran a menudo cerrados y de escala extrema (costosos de reproducir). La comunidad académica necesitaba bases **fuertes y accesibles**.

### Aporte LLaMA

1. Entrenar LMs competitivos con énfasis en **eficiencia**.
2. Documentar recetas de datos/arquitectura.
3. Liberar modelos que catalizaron un ecosistema (fine-tunes, RAG stacks, evaluación).

### Lectura para ElMisio

Aunque el prototipo actual sea LangChain + API, LLaMA justifica académicamente que el “cerebro” generativo es un **foundation LM** intercambiable: mañana podría ser un open-weight; hoy es un endpoint. El problema de tokens es **independiente del branding** del modelo.

### Comparación rápida con PaLM

| Aspecto | PaLM | LLaMA |
|---------|------|-------|
| Mensaje | Escala pathways / ultra-large | Open + efficient |
| Acceso típico | Cerrado | Pesos para research |
| Uso en tesis | Foundation cerrado de referencia | Foundation abierto de referencia |

---

## 5. Dónde incluirlo exactamente en el AnteProyecto

### Sección de `main.tex` (prioridad)

**§5.1 Fundamentos LLMs** — como **trabajo similar / paralelo** a `chowdhery2022palm`.

### Qué complementa

Diversifica la evidencia de foundation models (cerrado vs abierto/eficiente). Encadena con GPT-3 (`brown2020language`) y Transformer (`vaswani2017attention`).

### Texto sugerido (citar como trabajo similar)

```latex
En la misma línea de foundation models de gran escala ilustrada por PaLM \cite{chowdhery2022palm}, LLaMA \cite{touvron2023llama} ---incluido aquí como trabajo similar--- propone modelos de lenguaje abiertos y eficientes que alcanzan rendimientos competitivos con presupuestos de parámetros más moderados.
Esta referencia refuerza que el componente generativo de ElMisio se sustenta en LLMs de propósito general, cuyo costo de inferencia escala con la longitud del contexto y, por tanto, motiva las estrategias de reducción de tokens evaluadas en este anteproyecto.
```

### Refs existentes relacionadas

`chowdhery2022palm`, `brown2020language`, `vaswani2017attention`.

---

## 6. Función que cumple

1. Añadir el **polo open/efficient** frente a PaLM en §5.1.
2. Modernizar el mapa de LLMs más allá de GPT-3 únicamente.
3. Preparar posibles menciones a despliegue open-weight sin comprometer el prototipo API.
4. Cumplir la política de **trabajos similares** del director.

---

## 7. Relación con ElMisio y reducción de tokens

ElMisio: ChatBot de trámites (~45k tokens de material), Python + LangChain + FAISS + API.

- LLaMA no reduce tokens; define el **tipo de modelo** que consume el prompt RAG.
- Si se experimentara con un LLaMA local, el conteo de tokens seguiría gobernando VRAM/latencia.
- Las estrategias (summarization, pruning, compresión) se evalúan *sobre* ese LM, midiendo calidad (RAGAS, etc.) vs tokens.

**Mensaje:** foundation model abierto/eficiente ≠ solución al presupuesto de contexto; RAG + reducción siguen siendo el núcleo de la tesis.

---

## 8. Matices, riesgos y decisión

### Decisión recomendada

**Incluir como trabajo similar** a PaLM en §5.1 (duplicación bibliográfica recomendada por el director).

### Confianza

**Alta** (paper identificable); marcar preprint si el reglamento del programa lo exige.

### Matices y riesgos

| Riesgo | Detalle para el AnteProyecto |
|--------|------------------------------|
| Confundir LLaMA / Llama 2 / 3 | Citar solo `2302.13971` o migrar explícitamente. |
| Afirmar “ElMisio usa LLaMA” | Solo si es cierto; si no, citar como *familia foundation*. |
| Licencias | No profundizar legalmente en el AnteProyecto salvo que el marco lo pida. |
| Solapamiento con Brown/PaLM | Redacción: “trabajos similares de escala”, roles distintos. |
| Olvidar el puente a tokens | Cada mención de LLM debe cerrar en costo de contexto. |

### Frase de cierre

> Usar `touvron2023llama` para decir: “LLaMA es el foundation model abierto/eficiente gemelo de PaLM; lo citamos como trabajo similar en §5.1”.
