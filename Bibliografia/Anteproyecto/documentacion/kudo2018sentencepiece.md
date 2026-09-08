# kudo2018sentencepiece — SentencePiece: A simple and language independent subword tokenizer and detokenizer for Neural Text Processing

## Trabajo similar a

| Referencia existente | Por qué es similar (2–3 oraciones) | Diferencia clave |
|----------------------|------------------------------------|------------------|
| `sennrich2016neural` (BPE) | Ambos trabajos abordan **segmentación en subpalabras** para reducir vocabulario abierto y manejar palabras raras en NLP neuronal. SentencePiece implementa (entre otros) el algoritmo BPE de Sennrich et al. y lo empaqueta como herramienta de producción. En el AnteProyecto, ambos sirven para explicar qué es un **token** y cómo se construye el vocabulario del LLM. | Sennrich 2016 es el **paper algorítmico** de BPE sobre texto pre-tokenizado; SentencePiece es la **biblioteca/sistema** (EMNLP 2018 Demo) que aplica BPE/Unigram **directamente sobre texto crudo** (sin tokenizer lingüístico previo), con entrenamiento y detokenización unificados. |

---

## 1. Identificación y cómo verificar que existe

| Campo | Valor |
|-------|-------|
| **Key BibTeX** | `kudo2018sentencepiece` |
| **Título** | SentencePiece: A simple and language independent subword tokenizer and detokenizer for Neural Text Processing |
| **Autores** | Taku Kudo, John Richardson |
| **Año** | 2018 |
| **Venue** | EMNLP 2018 System Demonstrations |
| **ACL Anthology** | [https://aclanthology.org/D18-2012/](https://aclanthology.org/D18-2012/) |
| **DOI** | [10.18653/v1/D18-2012](https://doi.org/10.18653/v1/D18-2012) |
| **Código** | [https://github.com/google/sentencepiece](https://github.com/google/sentencepiece) |

### Checklist de verificación

1. Abrir ACL Anthology `D18-2012` y confirmar título, autores (Kudo & Richardson) y venue **EMNLP 2018 Demo**.
2. Verificar DOI `10.18653/v1/D18-2012`.
3. Confirmar que el paper presenta **SentencePiece** como tokenizer/detokenizer de subpalabras, no un LLM.
4. Opcional: revisar el README de `google/sentencepiece` (herramienta; la cita académica es el paper EMNLP).
5. Cruzar con `referencias_adicionales.bib` / bibliografía del AnteProyecto: key `kudo2018sentencepiece`.

### Peer-reviewed vs preprint

**Peer-reviewed.** EMNLP 2018 System Demonstrations.

**Confianza documental:** Alta.

---

## 2. Qué es (definición precisa)

### Qué ES

**SentencePiece** es un sistema de **tokenización y detokenización de subpalabras** independiente del idioma, diseñado para NLP neuronal. Entrena un modelo de segmentación (típicamente **BPE** o **Unigram LM**) sobre texto crudo y produce un mapeo reversible texto ↔ secuencia de IDs de subpalabras. Su aporte práctico es unificar preprocesamiento, vocabulario y reconstrucción del texto sin depender de tokenizers lingüísticos (espacios, reglas de puntuación por idioma).

En el AnteProyecto, SentencePiece es la referencia de **herramienta/sistema** que concreta cómo los modelos convierten caracteres en **tokens** facturables/contables.

### Qué NO es

- **No** es el paper original de BPE (`sennrich2016neural`): es un *demo/system* que lo implementa (y también Unigram).
- **No** es un LLM ni un modelo de embeddings.
- **No** es una estrategia de reducción de tokens tipo LLMLingua/pruning: define *qué cuenta como token*, no *cómo comprimir el prompt*.
- **No** es WordPiece “de Google BERT” como paper teórico (aunque el ecosistema de subword overlaps conceptualmente).
- **No** sustituye la discusión de ventana de contexto: tokenizar ≠ atender.

---

## 3. Conceptos previos necesarios

| Concepto | Definición operativa |
|----------|----------------------|
| **Token** | Unidad discreta que el modelo procesa; en APIs, suele ser la unidad de facturación. |
| **Subpalabra (subword)** | Fragmento menor que una palabra (p. ej. `##ción`) que permite vocabulario cerrado con cobertura abierta. |
| **BPE** | Byte-Pair Encoding: fusiona pares frecuentes de símbolos hasta un tamaño de vocabulario (`sennrich2016neural`). |
| **Unigram LM (SentencePiece)** | Alternativa de segmentación probabilística también soportada por SentencePiece. |
| **Vocabulario** | Conjunto finito de IDs de subpalabras que el modelo conoce. |
| **Texto crudo vs pre-tokenizado** | SentencePiece puede operar sin tokenizer de espacios previo; BPE clásico a menudo asumía whitespace tokenization. |
| **Detokenización** | Reconstruir texto legible desde IDs (crítico para generación). |
| **Tokenización multilingüe** | Mismo pipeline para idiomas con/sin espacios (japonés, chino, etc.). |
| **Conteo de tokens en RAG** | El mismo string puede tener distinto nº de tokens según el tokenizer del LLM usado. |
| **Overhead de prompt** | Más tokens de contexto → más costo/latencia; primero hay que *definir* el token. |

---

## 4. Explicación detallada del trabajo

### Problema que motiva SentencePiece

Antes de SentencePiece, muchos pipelines NLP:

1. Dependían de tokenizers específicos por idioma.
2. Separaban de forma frágil: normalización → tokenize → BPE → IDs → (luego) detokenize.
3. Fallaban o requerían reglas distintas en idiomas sin espacios claros.

Eso dificultaba sistemas multilingües y reproducibles.

### Mecánica (pedagógica)

1. Se alimenta un corpus de entrenamiento en texto crudo.
2. Se entrena un modelo de subpalabras (BPE o Unigram) con tamaño de vocabulario objetivo.
3. En inferencia, el texto de entrada se segmenta en piezas del vocabulario y se mapea a IDs.
4. Tras la generación, los IDs se detokenizan de forma consistente.

### Mensaje para un AnteProyecto de tokens + RAG

Sin una definición operativa de token, frases como “reducir tokens” o “contexto de 8k” son ambiguas. SentencePiece (junto a BPE) ancla:

- qué es un token de subpalabra,
- por qué el conteo depende del modelo/tokenizer,
- por qué un PDF administrativo en español puede “gastar” más o menos tokens según el vocabulario.

### Relación con BPE de Sennrich

| Aspecto | `sennrich2016neural` | `kudo2018sentencepiece` |
|---------|----------------------|-------------------------|
| Naturaleza | Algoritmo / paper de método | Sistema / demo de ingeniería |
| Entrada típica | A menudo pre-tokenizado | Texto crudo end-to-end |
| Algoritmos | BPE | BPE + Unigram (+ utilidades) |
| Uso en tesis | Definición histórica de BPE | Implementación citables y pipeline práctico |

---

## 5. Dónde incluirlo exactamente en el AnteProyecto

### Sección de `main.tex` (prioridad)

1. **§5.2 Definición y Función del Token** — como **trabajo similar / paralelo** a `sennrich2016neural`.
2. Opcional: pie de metodología (§6) al explicar cómo se contarán tokens en experimentos (tokenizer del proveedor vs noción de subword).

### Qué complementa

Complementa la definición de token vía BPE (`sennrich2016neural`). No compite con `jiang2023llmlingua` ni con FAISS: sitúa el *vocabulario* antes de hablar de *compresión* o *retrieval*.

### Texto sugerido (citar como trabajo similar)

```latex
La definición operativa de token se apoya en la segmentación por subpalabras tipo BPE \cite{sennrich2016neural}.
Como trabajo similar y herramienta de referencia, SentencePiece \cite{kudo2018sentencepiece} formaliza un pipeline de tokenización/detokenización independiente del idioma que implementa BPE (y Unigram) sobre texto crudo, lo que permite precisar cómo se construye el vocabulario y por qué el conteo de tokens depende del modelo utilizado.
En el marco de ElMisio, esta precisión es previa a cualquier comparación de estrategias de reducción: sin fijar qué es un token, el ahorro reportado no es comparable entre backends.
```

### Refs existentes relacionadas

`sennrich2016neural`, y en cadena `vaswani2017attention` (Transformer que consume esas secuencias de tokens).

---

## 6. Función que cumple

1. Proveer la **cita de sistema/demo** gemela a BPE para §5.2.
2. Explicitar que tokenizar es un **proceso de ingeniería reproducible**, no solo un concepto abstracto.
3. Facilitar la pedagogía: estudiante verifica ACL + GitHub.
4. Evitar que “token” quede definido solo por la UI del proveedor de API sin anclaje bibliográfico.
5. Cumplir la recomendación del director de **duplicación bibliográfica** con trabajos similares.

---

## 7. Relación con ElMisio y reducción de tokens

ElMisio (ChatBot de trámites de Misiones) usa prototipo Python + LangChain + FAISS + API. El corpus (~45k tokens de dominio) y cada prompt se miden en tokens del modelo elegido.

**Implicaciones prácticas:**

1. El mismo párrafo del PDF puede tener conteos distintos en Llama vs GPT vs otro tokenizer.
2. SentencePiece/BPE explican *por qué* existen esas diferencias (vocabulario de subpalabras).
3. Las estrategias de reducción (pruning, summarization, LLMLingua) actúan *después*: disminuyen cuántos tokens entran al contexto, pero no redefinen el tokenizer del LLM.
4. Al reportar “ahorro del X%”, declarar el tokenizer/modelo usado.

**Relación con ~45k tokens:** el número del corpus es una estimación bajo un esquema de conteo; SentencePiece ayuda a justificar metodológicamente ese conteo si se usa un modelo SentencePiece-like, o a contrastarlo con el contador oficial de la API.

---

## 8. Matices, riesgos y decisión

### Decisión recomendada

**Incluir como trabajo similar** (duplicación bibliográfica recomendada por el director) junto a `sennrich2016neural` en §5.2.

### Confianza

**Alta.**

### Matices y riesgos

| Riesgo | Detalle para el AnteProyecto |
|--------|------------------------------|
| Confundir demo con algoritmo | Dejar claro: BPE = Sennrich; SentencePiece = sistema que lo implementa. |
| Confundir con reducción | No presentar SentencePiece como técnica de compresión de prompts. |
| Tokenizer del proveedor ≠ SentencePiece | Muchos APIs usan tokenizers propios; citar SentencePiece como *familia/concepto*, no como “el tokenizer exacto de Groq/OpenAI”. |
| Solo GitHub sin paper | La ficha exige ACL/DOI; el repo es evidencia auxiliar. |
| Exceso de detalle de Unigram | En AnteProyecto basta BPE + mención de Unigram. |

### Opcional vs incluir

Solo sería opcional si §5.2 ya define token de forma muy breve solo con Sennrich. Aun así, el director pidió gemelos: **incluir**.

### Frase de cierre

> Usar `kudo2018sentencepiece` para decir: “además del BPE clásico, SentencePiece es el sistema de referencia que hace operativa la tokenización por subpalabras; lo citamos como trabajo similar en la definición de token”.
