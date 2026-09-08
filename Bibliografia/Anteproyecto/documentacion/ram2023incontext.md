# ram2023incontext — In-Context Retrieval-Augmented Language Models

## 1. Identificación y cómo verificar que existe

| Campo | Valor |
|-------|--------|
| **Key BibTeX** | `ram2023incontext` |
| **Título** | In-Context Retrieval-Augmented Language Models |
| **Autores** | Ori Ram, Yoav Levine, Itay Dalmedigos, Dor Muhlgay, Amnon Shashua, Kevin Leyton-Brown, Yoav Shoham |
| **Venue** | Transactions of the Association for Computational Linguistics (**TACL**), Volume 11 |
| **Páginas** | 1316–1331 |
| **Año** | 2023 |
| **Publisher** | MIT Press |
| **DOI** | 10.1162/tacl_a_00605 |
| **Anthology** | https://aclanthology.org/2023.tacl-1.75/ |
| **PDF** | https://aclanthology.org/2023.tacl-1.75.pdf |
| **Tipo** | Artículo de **journal** TACL (peer-reviewed, alto prestigio en NLP) |

**Cómo verificar que existe:**

1. Abrir https://aclanthology.org/2023.tacl-1.75/ y confirmar metadatos TACL.  
2. Verificar DOI 10.1162/tacl_a_00605 en la página o en el PDF.  
3. Leer el abstract: debe definir **In-Context RALM** como prepend de documentos de grounding **sin entrenar ni modificar** el LM.  
4. Contrastar con `@article{ram2023incontext}` en `referencias_adicionales.bib`.  
5. Opcional: confirmar en Crossref el DOI.

**Estado editorial:** TACL 2023 — cita formal excelente; preferible a blogs o solo arXiv cuando se habla del diseño modular del prototipo.

---

## 2. Qué es (definición precisa)

**In-Context RALM** (*In-Context Retrieval-Augmented Language Model*) es la formulación en la que:

1. Existe un **corpus de grounding** (documentos externos).  
2. Un **retriever** selecciona documentos relevantes en tiempo de generación.  
3. Esos documentos se **anteponen (prepend)** a la entrada del LM.  
4. La **arquitectura y los pesos del LM permanecen intactos** — no hay módulos nuevos de fusión ni fine-tuning obligatorio del generador.

El paper muestra que, incluso con retrievers **off-the-shelf** de propósito general, las ganancias en language modeling son **sorprendentemente grandes** a través de tamaños de modelo y corpora diversos. Además, el mecanismo de retrieval/ranking puede **especializarse** al setting RALM para empujar aún más el rendimiento.

**Conclusión de los autores (parafraseada):** In-Context RALM tiene potencial para masificar el *grounding* de LMs, especialmente cuando el modelo preentrenado debe usarse **sin modificación** o **vía API**.

**Relación con términos vecinos:**

- **RALM:** familia general “LM + retrieval en generación”.  
- **RAG (Lewis et al.):** instancia influyente (a menudo con entrenamiento conjunto).  
- **In-Context RALM:** subclase que opera **solo por el contexto**.  
- **REPLUG:** desarrollo/énfasis black-box muy alineado (Shi et al., 2024).

---

## 3. Conceptos previos necesarios

1. **Language modeling** y perplexity / next-token prediction como métricas de LM.  
2. **Grounding / attribution:** anclar generación a fuentes; reducir alucinaciones factuales.  
3. **Retriever off-the-shelf** vs. specialized ranking.  
4. **API access:** el paper lo menciona explícitamente como escenario motivador.  
5. **REALM / RAG / FiD:** línea histórica — Ram et al. simplifican el *deployment* respecto a enfoques que tocan la arquitectura.  
6. **Ventana de contexto:** prepend consume tokens; hay un límite práctico (`press2022alibi`, `liu2024lost`).  
7. **LangChain** como orquestador que implementa de facto este patrón.

---

## 4. Explicación detallada del trabajo

### 4.1 Problema

Los RALM existentes suelen **modificar** el LM para incorporar información externa. Eso:

- Complica el despliegue.  
- Dificulta reutilizar checkpoints públicos/comerciales.  
- Choca con el mundo real de APIs.

### 4.2 Alternativa propuesta

Dejar el LM igual y hacer el trabajo en el **prompt**:

```text
[documentos recuperados] + [prefijo / query / contexto de generación]
```

### 4.3 Hallazgos clave (nivel AnteProyecto)

- Ganancias sustanciales de LM performance con retrievers genéricos.  
- Mejoras adicionales si se especializa retrieval/ranking al escenario RALM.  
- Relevancia directa para escenarios **API-only**.  
- Beneficios colaterales: mitigar texto factualmente incorrecto y ofrecer **atribución** natural a fuentes.

### 4.4 Por qué es pedagógico

Sirve como **definición canónica** de lo que el prototipo ElMisio *ya es* a nivel conceptual: no se entrena GPT/Llama propio; se recupera de FAISS y se arma un prompt.

### 4.5 Matiz importante sobre tokens

In-Context RALM **introduce** tokens de grounding. Por tanto, en un AnteProyecto sobre *reducción* de tokens, esta cita:

- Justifica **por qué** hay un contexto recuperado (calidad, grounding).  
- Obliga a estudiar **cómo** acotar ese contexto (estrategias §5.4).  

No es una técnica de compresión; es el **baseline arquitectónico** sobre el cual se comprime/poda/adapta.

---

## 5. Dónde incluirlo exactamente en el AnteProyecto

| Sección | Función textual |
|---------|-----------------|
| **§5.3 RAG** | Definir RALM in-context como modalidad central del marco teórico. |
| **§6 Herramientas** | Fundamentar el diseño modular Python + LangChain + API. |
| **Línea histórica** | Después de REALM/RAG; antes o junto a REPLUG. |
| **Metodología** | Declarar que el generador se usa sin modificación. |

**Párrafo modelo:**

> Siguiendo la formulación de In-Context RALM (Ram et al., 2023), el sistema experimental condiciona al modelo de lenguaje mediante documentos recuperados antepuestos a la entrada, sin alterar la arquitectura del LM. Este diseño es compatible con el acceso por API y con la orquestación mediante LangChain, y constituye la base sobre la cual se comparan estrategias de reducción del volumen de tokens del contexto recuperado.

**Orden de citas sugerido en un mismo párrafo histórico:**  
`guu2020realm` → `lewis2020retrieval` → `ram2023incontext` → `shi2024replug`.

---

## 6. Función que cumple

1. **Definición operativa** del chatbot RAG del AnteProyecto.  
2. **Puente teórico** hacia APIs (antes incluso de REPLUG).  
3. **Justificación de no fine-tuning** del generador en la tesis.  
4. **Ancla de grounding/atribución** (útil al hablar de confianza en respuestas de trámites).  
5. **Punto de partida** para argumentar la necesidad de estrategias de reducción: si el RALM in-context mete documentos, hay que gestionar su presupuesto de tokens.

---

## 7. Relación con ElMisio y reducción de tokens

**ElMisio necesita grounding:** reglamentos, requisitos, horarios no pueden depender solo de la memoria paramétrica del LLM.

**In-Context RALM encaja porque:**

- El corpus es local (PDFs indexados).  
- El LLM es externo.  
- Se requiere trazabilidad (“según el documento X…”).

**Reducción de tokens — relación estructural:**

| Capa | Rol |
|------|-----|
| In-Context RALM | Define *que* el contexto recuperado entra al prompt |
| Embeddings + FAISS | Eligen *qué* entra |
| Adaptive-RAG / Self-RAG / CRAG | Deciden *cuándo* / *si* entra |
| LLMLingua / Selective Context / RECOMP / pruning | Reducen *cuánto* texto entra |
| ALiBi / LongRAG / Lost in the Middle | Explican límites de *cuán largo* puede ser |

Ram et al. ocupan la **primera capa**. Sin ellos (o un equivalente), el resto de estrategias flotan sin arquitectura.

**Implicación práctica:** el baseline experimental del AnteProyecto *es* un In-Context RALM; las estrategias de reducción son tratamientos sobre ese baseline.

---

## 8. Matices, riesgos y decisión

### Matices

- Enfocado en language modeling / corpora de grounding generales; ElMisio es QA administrativo — transferible en arquitectura, no idéntico en métricas.  
- “Sorprendentemente grande” es claim del paper; en el AnteProyecto citar con sobriedad y, si se replica, medir con RAGAS/ARES.  
- Prepend de muchos docs choca con límites de contexto y con *lost in the middle*.  
- Especializar el ranking (como sugiere el paper) es una mejora posible del prototipo, no un requisito mínimo.

### Riesgos

- Duplicar el mismo párrafo con REPLUG sin distinguir matices (Ram = formalización TACL; Shi = énfasis black-box a escala).  
- Presentar In-Context RALM como “método de reducción de tokens” — **incorrecto**.

### Decisión recomendada

| Criterio | Recomendación |
|----------|----------------|
| ¿Incluir? | **Sí**, casi obligatoria en §5.3 y §6. |
| Confianza | **Alta**. |
| Prioridad relativa | Junto a Lewis RAG; pareja natural de REPLUG. |
| Redacción | Usar el nombre **In-Context RALM** al menos una vez (término del paper). |

**Veredicto:** incluir. Es la cita que convierte el prototipo “LangChain + FAISS + API” en un objeto teórico nombrable y defendible ante un tribunal de tesis.
