# izacard2021fid — Fusion-in-Decoder (FiD)

## 1. Identificación y cómo verificar que existe

| Campo | Valor |
|-------|--------|
| **Key BibTeX** | `izacard2021fid` |
| **Título completo** | Leveraging Passage Retrieval with Generative Models for Open Domain Question Answering |
| **Autores** | Gautier Izacard, Edouard Grave |
| **Año** | 2021 |
| **Venue** | EACL 2021 (16th Conference of the European Chapter of the Association for Computational Linguistics: Main Volume) |
| **Páginas** | 874–880 |
| **DOI** | [10.18653/v1/2021.eacl-main.74](https://doi.org/10.18653/v1/2021.eacl-main.74) |
| **URL oficial (ACL Anthology)** | https://aclanthology.org/2021.eacl-main.74/ |
| **PDF** | https://aclanthology.org/2021.eacl-main.74.pdf |
| **arXiv** | Suele circular como preprint asociado al trabajo FiD (verificar en la página ACL el enlace “preprint” / versiones); la cita canónica es EACL 2021. |
| **Código** | Implementaciones de referencia asociadas a Facebook Research / Izacard & Grave (Fusion-in-Decoder); confirmar repo vigente al momento de la reproducción. |
| **Nombre corto** | **FiD** (Fusion-in-Decoder) |

### Checklist de verificación

1. Abrir ACL Anthology `2021.eacl-main.74` y leer el título completo (no solo “FiD”).
2. Confirmar autores Izacard & Grave, EACL 2021, páginas 874–880.
3. Verificar DOI `10.18653/v1/2021.eacl-main.74`.
4. En el PDF, localizar la sección de método donde describe encodear pasajes **por separado** y fusionar en el **decoder**.
5. Asegurar que en el AnteProyecto no se confunde FiD con RAG de Lewis et al. (`lewis2020retrieval`): son arquitecturas relacionadas pero distintas.

**Estado de verificación:** Paper de conferencia peer-reviewed (EACL 2021). Citar ACL Anthology / DOI.

---

## 2. Qué es (definición precisa)

**Fusion-in-Decoder (FiD)** es una arquitectura de QA generativo open-domain en la que un encoder (p. ej. T5) procesa **cada pasaje recuperado de forma independiente** (junto con la pregunta), y el **decoder** atiende a la concatenación de todas las representaciones encoder para **fusionar evidencia** al generar la respuesta. Permite escalar el número de pasajes mejor que concatenar todo en un único encoder con atención plena desde el inicio.

**Qué NO es:**

- No es solo “RAG” de Lewis et al.: RAG combina retriever con BART y marginaliza latentes de documentos; FiD enfatiza fusión multi-pasaje en el decoder de un seq2seq.
- No es un método de compresión de tokens tipo LLMLingua: FiD **consume** muchos pasajes en el modelo generativo (en el paper original, entrenamiento/finetuning del generador).
- No es un retriever: asume pasajes ya recuperados (BM25/DPR/etc.).
- No es automáticamente el diseño del prototipo ElMisio vía API black-box: FiD clásico **fine-tunea** un encoder–decoder; ElMisio usa LLM por API. La cita es **arquitectural/conceptual**, no un drop-in.

---

## 3. Conceptos previos necesarios

| Concepto | Definición |
|----------|------------|
| **Seq2seq / encoder–decoder** | Arquitectura (T5, BART) que encodea entrada y genera salida token a token en el decoder. |
| **Open-domain QA generativo** | La respuesta se *genera*, no solo se extrae un span del pasaje. |
| **Atención en el decoder** | El decoder puede atender a estados del encoder; en FiD, a la unión de estados de muchos pasajes. |
| **Fusión temprana vs tardía** | Temprana: mezclar pasajes antes/durante encoding conjunto. Tardía (FiD): fusionar en el decoder. |
| **Escalado con \(k\) pasajes** | Concatenar \(k\) pasajes en un solo encoder cuesta atención ~lineal/cuadrática en la longitud total; FiD encodea en paralelo por pasaje. |
| **Retriever + reader/generator** | Pipeline de dos etapas: recuperar → generar/leer. |
| **Evidence aggregation** | Combinar indicios distribuidos en varios documentos (típico en preguntas que no están en un único párrafo). |
| **Black-box LLM + prepend** | Patrón del prototipo (Ram/REPLUG): se anteponen textos al prompt sin modificar pesos del LLM; distinto de FiD fine-tuned. |
| **Context window** | Límite de tokens; aunque FiD escale mejor el encoding, el decoder y el despliegue real siguen acotados. |

Esquema conceptual FiD:

\[
\begin{aligned}
\mathbf{H}_i &= \mathrm{Encoder}([q; p_i]), \quad i=1\ldots k \\
y &= \mathrm{Decoder}(\mathbf{H}_1 \Vert \mathbf{H}_2 \Vert \ldots \Vert \mathbf{H}_k)
\end{aligned}
\]

donde \(\Vert\) denota concatenación de representaciones para la atención del decoder.

---

## 4. Explicación detallada del trabajo

### Idea central

Cuando se recuperan muchos pasajes, un generador que los concatena todos como una sola entrada sufre límites de longitud y de cómputo. Izacard y Grave muestran que **encodear cada pasaje por separado** y **fusionar solo en el decoder** permite aprovechar decenas de pasajes y alcanzar (en su momento) SOTA en benchmarks open-domain QA.

### Cómo funciona (pedagógico)

1. Un retriever (p. ej. DPR o BM25) entrega \(p_1,\ldots,p_k\).
2. Para cada \(i\), se forma la entrada `pregunta: q  pasaje: p_i` y se pasa por el **encoder**.
3. Los estados encoder se concatenan.
4. El **decoder** genera la respuesta atendiendo a toda esa evidencia fusionada.
5. Entrenamiento: maximizar verosimilitud de la respuesta correcta dado el conjunto de pasajes.

### Aportes principales

- Arquitectura simple y efectiva para **multi-passage generation**.
- Mejor uso de \(k\) grande respecto a concatención ingenua.
- Influencia fuerte en la literatura RAG/QA generativa posterior (línea histórica: REALM/RAG → FiD → variantes modernas).

### Experimentos típicos

- Exact Match en Natural Questions, TriviaQA, etc.
- Curvas de desempeño al aumentar el número de pasajes recuperados.
- Comparación con RAG (Lewis) y lectores extractivos.
- Ablations sobre fusión y título/metadatos de pasajes.

### Relación con reducción de tokens / RAG

Paradoja útil para el AnteProyecto: FiD **incentiva usar más pasajes** en el generador, mientras el TFC busca **reducir tokens** enviados a un LLM API. Por eso FiD se cita para:

1. Entender cómo la literatura fusiona evidencia multi-documento.
2. **Contrastar** con el diseño ElMisio (prepend limitado + compresión/pruning).
3. Motivar LongRAG / ventanas largas vs estrategias de reducción: no hay una sola filosofía.

En otras palabras: FiD explica el *porqué* de inyectar muchos fragmentos; el AnteProyecto estudia *cómo no pagar* ese costo en APIs comerciales.

---

## 5. Dónde incluirlo exactamente en el AnteProyecto

- **Sección 5.3** — *Definición y Arquitectura* de RAG (evolución arquitectónica retrieve → generate).
- Opcionalmente un párrafo de contraste en **5.4** (LongRAG / más contexto vs compresión).
- **No** como herramienta directa de la sección 6 (no es librería del prototipo).

**Idea del texto actual que complementa:** la definición de RAG basada en `lewis2020retrieval`. FiD amplía el mapa: no todo sistema retrieve-augmented fusiona evidencia igual.

**Texto sugerido:**

> Junto al modelo RAG de Lewis et al. \cite{lewis2020retrieval}, la arquitectura Fusion-in-Decoder \cite{izacard2021fid} constituye una referencia clásica para la generación open-domain a partir de múltiples pasajes: cada fragmento se encodea de manera independiente y la evidencia se fusiona en el decodificador. Esta línea contrasta con el prototipo del presente trabajo, basado en LLMs accesibles por API y en estrategias explícitas de reducción de tokens previas al *prompt*, pero resulta útil para situar históricamente las decisiones de inyección de contexto.

**Complementa a:**

| Key | Por qué |
|-----|---------|
| `lewis2020retrieval` | Paradigmas RAG vs FiD. |
| `jiang2024longrag` | Otra vía: contextos largos / retrieval a escala. |
| `guu2020realm` (adicional) | Precursor retrieve-augmented. |
| `ram2023incontext` / `shi2024replug` | Contraste con LLM black-box del prototipo. |

---

## 6. Función que cumple

- Fundamentar la **línea histórica** de generación con pasajes múltiples.
- Contrastar **fusión en decoder** vs **prepend a LLM API**.
- Explicar por qué muchos sistemas quieren \(k\) alto (motivación del problema de tokens).
- Justificar conceptualmente métricas de *context recall* (hacer falta varios fragmentos).
- Evitar que el marco teórico quede solo en “RAG = Lewis 2020”.
- Servir de puente hacia LongRAG y hacia estrategias de reducción como respuesta moderna al costo.

---

## 7. Relación con ElMisio y el objetivo de reducción de tokens

ElMisio no entrenará un T5-FiD sobre PDFs de Silicon Misiones (fuera de alcance: no fine-tuning masivo del generador). Sí puede:

- Recuperar varios chunks de un mismo trámite (requisitos + arancel + lugar de presentación).
- Concatenarlos en el prompt (análogo *naive* a “fusionar evidencia”).
- Medir que a veces **hace falta más de un chunk** → tensión con reducir tokens.

La tesis puede usar FiD como argumento: “la literatura muestra ganancias al fusionar muchos pasajes; por tanto, comparar estrategias de reducción debe cuidar no destruir evidencia multi-fragmento”, evaluando con RAGAS (Context Recall, Faithfulness).

Overhead financiero: cada chunk extra en Groq/OpenAI tiene precio; FiD motiva el problema, no la solución de compresión.

---

## 8. Matices, riesgos y decisión

### Malentendidos a evitar

- Presentar FiD como método de reducción de tokens (es lo opuesto en espíritu: escala \(k\)).
- Decir que LangChain “implementa FiD” al hacer RAG con ChatGPT: el prepend no es Fusion-in-Decoder.
- Confundir el título largo del paper con un paper distinto de “retrieval only”.
- Omitir que requiere (en origen) entrenamiento del seq2seq.

### Decisión sugerida

**Incluir con matiz:** marco teórico RAG (5.3), como contraste arquitectónico; no como estrategia de la lista 5.4 de reducción.

**Confianza:** Alto.

### Por qué citar FiD si ElMisio no fine-tunea T5

Porque el AnteProyecto necesita un **mapa arquitectónico**, no solo una lista de librerías. FiD responde a la pregunta: “¿cómo fusionaban evidencia multi-pasaje los sistemas SOTA de QA generativo?”. Esa respuesta explica la presión hacia k alto y, por tanto, motiva el problema de tokens cuando el generador pasa a ser un LLM de API con cobro por token.

### Contrastes que el estudiante debe redactar

1. **FiD vs RAG (Lewis):** distinta forma de combinar documentos y de entrenar el generador.
2. **FiD vs prepend in-context:** FiD modifica/entrena encoder–decoder; ElMisio congela el LLM (Groq/OpenAI).
3. **FiD vs LongRAG:** ambos valoran mucha evidencia; LongRAG enfatiza documentos/retrieval de larga extensión.
4. **FiD vs compresión:** filosofías opuestas (fusionar más vs enviar menos); el TFC mide cuál conviene bajo costo API + RAGAS.

### Señal para la evaluación

Si Context Recall sube al aumentar k pero Faithfulness/Answer Quality no, el sistema se parece al régimen “más pasajes” de FiD sin capacidad real de fusionarlos bien en un prompt concatendo: ahí cobran sentido re-ranking y compresión.

