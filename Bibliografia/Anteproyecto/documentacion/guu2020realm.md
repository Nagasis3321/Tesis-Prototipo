# guu2020realm — REALM: Retrieval-Augmented Language Model Pre-Training

## 1. Identificación y cómo verificar que existe

| Campo | Valor |
|-------|--------|
| **Key BibTeX** | `guu2020realm` |
| **Título** | Retrieval Augmented Language Model Pre-Training |
| **Nombre corto** | **REALM** |
| **Autores** | Kelvin Guu, Kenton Lee, Zora Tung, Panupong Pasupat, Mingwei Chang |
| **Venue** | ICML 2020 |
| **Series** | Proceedings of Machine Learning Research (PMLR), volume 119 |
| **Páginas** | 3929–3938 |
| **URL oficial** | https://proceedings.mlr.press/v119/guu20a.html |
| **Publisher** | PMLR |
| **Tipo** | Artículo peer-reviewed en conferencia top de ML (ICML) |

**Cómo verificar que existe:**

1. Abrir https://proceedings.mlr.press/v119/guu20a.html (PMLR).  
2. Confirmar título, autores, volumen 119 y páginas.  
3. Descargar el PDF desde PMLR (no confundir con posts informales).  
4. Verificar que el abstract/introdución describe preentrenamiento de LM **aumentado con retrieval** de un corpus de conocimiento (p. ej. Wikipedia).  
5. Contrastar con `@inproceedings{guu2020realm}` en `referencias_adicionales.bib` (incluye `note = {Known as REALM}`).

**Nota de citación:** en texto suele decirse “REALM (Guu et al., 2020)”. El título formal en PMLR es *Retrieval Augmented Language Model Pre-Training*.

---

## 2. Qué es (definición precisa)

**REALM** es un método de **preentrenamiento** de modelos de lenguaje que **integra un módulo de retrieval** como parte del proceso de aprendizaje: el modelo no solo predice tokens a partir de contexto local, sino que **recupera documentos de un corpus grande** y usa esa evidencia para mejorar la predicción, de forma que el retriever y el LM se benefician mutuamente durante el entrenamiento.

Ideas centrales:

- **Memoria paramétrica** (pesos del LM) + **memoria no paramétrica** (corpus indexado).  
- El retrieval se vuelve un componente **aprendible** dentro del pipeline de preentrenamiento.  
- Objetivo: mejorar tareas que requieren **conocimiento factual** (p. ej. open-domain QA) al no forzar a almacenar todo el mundo en los pesos.

**Definición corta:** REALM es un **precursor fundacional** de la línea “LM + retrieval”, contemporáneo/cercano al auge que popularizó **RAG** (Lewis et al., 2020) y anterior a las variantes in-context / black-box modernas.

**Qué NO es:** no es el stack LangChain; no es FAISS-only tutorial; no es un paper de compresión de prompts. Es **historia y fundamento** del marco teórico RAG.

---

## 3. Conceptos previos necesarios

1. **Preentrenamiento de LM** (masked LM / predicción de tokens) y transferencia a downstream.  
2. **Open-domain QA:** responder con evidencia potencialmente en todo Wikipedia/web.  
3. **Retriever denso aprendible** vs. BM25 fijo.  
4. **Memoria no paramétrica:** el corpus como almacén externo de hechos.  
5. **Diferencia pretrain-time vs. inference-time retrieval:** REALM enfatiza retrieval en **preentrenamiento**; muchos sistemas actuales (incluido ElMisio) hacen retrieval sobre todo en **inferencia** sin re-pretrain.  
6. **RAG de Lewis et al. (2020):** lectura conjunta casi obligatoria — RAG suele ser la referencia “de producto/seq2seq” más citada; REALM ancla el hilo de *pretraining*.  
7. **FiD, In-Context RALM, REPLUG:** evoluciones posteriores de cómo inyectar pasajes.

---

## 4. Explicación detallada del trabajo

### 4.1 Motivación histórica (2019–2020)

Los LMs grandes memorizan hechos en parámetros, pero:

- El conocimiento del mundo cambia.  
- No todo cabe en los pesos.  
- Actualizar hechos implica reentrenar.

La pregunta de REALM: ¿podemos **preentrenar** un LM que **aprenda a recuperar** evidencia útil de un corpus textual masivo?

### 4.2 Esquema conceptual

Durante el preentrenamiento:

1. Ante una entrada (p. ej. con máscaras / necesidad de conocimiento),  
2. Un retriever propone documentos del corpus,  
3. El modelo usa esa evidencia para mejorar la predicción,  
4. La señal de aprendizaje puede actualizar también al retriever (en el diseño REALM).

Así nace un sistema híbrido paramétrico/no paramétrico.

### 4.3 Legado científico

REALM ayudó a consolidar el vocabulario y la agenda:

- Retrieval como parte del LM, no solo como IR separado.  
- Evaluación en tareas knowledge-intensive.  
- Camino hacia RAG, RETRO, Atlas, RALM in-context, etc.

### 4.4 Cómo leerlo hoy (2026) en un AnteProyecto de chatbot

No se espera reimplementar el preentrenamiento REALM. Se espera:

- Citarlo como **hito**.  
- Explicar la transición: de “retrieval en pretrain” a “retrieval en inferencia con LLM API” (Ram/REPLUG).  
- Usarlo para mostrar que la idea RAG **no nace** con LangChain en 2022–2023.

### 4.5 Relación con reducción de tokens (a distancia)

REALM no estudia LLMLingua. Pero sí introduce la tensión eterna:

- Más evidencia recuperada → más señal potencial → **más contexto que hay que gestionar**.  
- Esa tensión, en sistemas in-context modernos, se vuelve problema de **presupuesto de tokens**.

---

## 5. Dónde incluirlo exactamente en el AnteProyecto

| Sección | Uso recomendado |
|---------|-----------------|
| **§5.3 RAG — fundamentos / línea histórica** | Primer eslabón: REALM → RAG (Lewis) → FiD → RALM in-context / REPLUG → adaptativos 2024. |
| **Marco teórico (introducción al estado del arte)** | Párrafo de antecedentes. |
| **NO** como tool del prototipo | Evitar decir “usamos REALM” si solo se usa LangChain+FAISS. |

**Párrafo modelo:**

> La integración sistemática de retrieval en modelos de lenguaje se consolida con trabajos fundacionales como REALM (Guu et al., 2020), que incorpora recuperación de un corpus de conocimiento durante el preentrenamiento, y RAG (Lewis et al., 2020), que populariza la generación aumentada por recuperación. El prototipo del presente AnteProyecto se alinea, en cambio, con desarrollos posteriores de RALM *in-context* (Ram et al., 2023; Shi et al., 2024), más adecuados para LLMs accesibles por API.

**Diagrama mental (mapa_relevancia):**  
`guu2020realm` → `lewis2020retrieval` → `izacard2021fid` → variantes adaptativas.

---

## 6. Función que cumple

1. **Ancla histórica** del capítulo RAG.  
2. **Credibilidad académica:** muestra que el alumno conoce el origen, no solo librerías.  
3. **Contraste pedagógico** pretrain-retrieval vs. inference-prepend.  
4. **Puente** hacia DPR/embeddings densos (misma época de eclosión del retrieval neural).  
5. **Evita presentismo:** LangChain no “inventó” RAG.

---

## 7. Relación con ElMisio y reducción de tokens

**Relación directa con ElMisio:** baja en implementación, alta en **marco conceptual**.

- ElMisio indexa un corpus institucional (análogo a la “memoria no paramétrica”).  
- El LLM aporta fluidez lingüística (memoria paramétrica).  
- La diferencia: ElMisio **no** re-preentrena un LM estilo REALM; recupera en inferencia.

**Relación con reducción de tokens:**

| Aspecto | Comentario |
|---------|------------|
| Indirecta | Funda por qué hay un corpus externo que luego hay que recortar/seleccionar. |
| No operativa | No propone un algoritmo de pruning/compresión. |
| Narrativa útil | “Desde REALM hasta hoy, el cuello de botella pasó del pretrain al **costo del contexto en APIs**”. |

Esa última frase es excelente para la justificación del tema de tesis.

---

## 8. Matices, riesgos y decisión

### Matices

- Paper de **2020**: el stack experimental (TPU, Wikipedia, MLs de entonces) difiere del prototipo 2026.  
- No confundir REALM con RAG de Lewis: son trabajos **distintos** aunque de la misma familia conceptual y año.  
- REALM es más “heavy research pretraining”; el AnteProyecto es “systems/RAG applied”.  
- La nota `Known as REALM` en el `.bib` ayuda a lectores que buscan el acrónimo.

### Riesgos

- Dedicar demasiado espacio a REALM y poco a estrategias de reducción (desbalance temático).  
- Sugerir que el aporte de la tesis es “proponer REALM”.  
- Citar solo REALM y olvidar Lewis si `lewis2020retrieval` ya está en el proyecto — ambos deben convivir.

### Decisión recomendada

| Criterio | Recomendación |
|----------|----------------|
| ¿Incluir? | **Sí**, en fundamentos §5.3. |
| Extensión en texto | **1 párrafo** histórico + citas en cadena; no sección entera. |
| Confianza | **Alta** (fundacional). |
| Prioridad vs. Ram/REPLUG | Histórica alta; operativa menor. |

**Veredicto:** incluir como **cimiento**. Sin REALM (y RAG), el relato del AnteProyecto empieza demasiado tarde; con demasiado REALM, se desvía del foco de tokens. El equilibrio es un párrafo bien citado.

---

## Anexo A — Línea histórica sugerida (una sola oración larga)

> Tras los primeros sistemas que integran retrieval en el ciclo de lenguaje —notablemente REALM (Guu et al., 2020) en preentrenamiento e ICML, y RAG (Lewis et al., 2020) en generación aumentada— la literatura evoluciona hacia arquitecturas de fusión de pasajes (p. ej. FiD), formulaciones *in-context* compatibles con APIs (Ram et al., 2023; Shi et al., 2024) y mecanismos adaptativos o correctivos que deciden cuándo y qué recuperar (Asai et al., 2024; Yan et al., 2024; Jeong et al., 2024), marco en el cual el presente AnteProyecto sitúa la comparación de estrategias de reducción de tokens sobre un prototipo modular.

Esa oración puede abrirse en 2–3 frases si el estilo del capítulo lo pide; el orden de keys es el importante.

---

## Anexo B — Qué decir y qué no decir

| Decir | No decir |
|------|----------|
| “REALM es un precursor del LM+retrieval” | “Nuestro chatbot implementa REALM” |
| “Combina memoria paramétrica y no paramétrica” | “REALM comprime prompts” |
| “Motiva el corpus externo de ElMisio” | “REALM reemplaza a LangChain” |
| “Se distingue del RALM in-context moderno” | “REALM y RAG son el mismo paper” |

Mantener esta tabla a la vista al redactar §5.3 evita anacronismos.

