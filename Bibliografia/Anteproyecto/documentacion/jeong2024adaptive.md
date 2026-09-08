# jeong2024adaptive — Adaptive-RAG: Learning to Adapt Retrieval-Augmented Large Language Models through Question Complexity

## 1. Identificación y cómo verificar que existe

| Campo | Valor |
|-------|--------|
| **Key BibTeX** | `jeong2024adaptive` |
| **Título** | Adaptive-RAG: Learning to Adapt Retrieval-Augmented Large Language Models through Question Complexity |
| **Autores** | Soyeong Jeong, Jinheon Baek, Sukmin Cho, Sung Ju Hwang, Jong Park |
| **Venue** | NAACL 2024 (Long Papers) |
| **Páginas** | 7036–7050 |
| **Lugar** | Mexico City, Mexico |
| **DOI** | 10.18653/v1/2024.naacl-long.389 |
| **Anthology** | https://aclanthology.org/2024.naacl-long.389/ |
| **PDF** | https://aclanthology.org/2024.naacl-long.389.pdf |
| **Código** | https://github.com/starsuzi/Adaptive-RAG |
| **Tipo** | Artículo peer-reviewed en conferencia ACL (NAACL) |

**Cómo verificar que existe:**

1. Abrir la página de ACL Anthology y confirmar título, autores, volumen NAACL 2024 y DOI.  
2. Descargar el PDF oficial (no solo un blog).  
3. Verificar que el abstract habla de seleccionar dinámicamente entre **no-retrieval**, **RAG de un paso** y **RAG iterativo** según complejidad de la pregunta.  
4. Contrastar con `referencias_adicionales.bib` (`@inproceedings{jeong2024adaptive, ...}`).  
5. Opcional: clonar el repo GitHub citado y comprobar README alineado al paper.

**Estado editorial:** publicación formal NAACL 2024 — cita “fuerte” para el AnteProyecto (preferible a preprints cuando hay equivalente peer-reviewed).

---

## 2. Qué es (definición precisa)

**Adaptive-RAG** es un *framework* de pregunta-respuesta que **elige dinámicamente la estrategia de retrieval-augmented generation** según la **complejidad de la consulta**.

En concreto, no asume que *toda* consulta necesita el mismo pipeline:

| Nivel (idea) | Estrategia típica | Costo / contexto |
|--------------|-------------------|------------------|
| Simple | **Sin retrieval** (solo el LLM paramétrico) | Mínimos tokens de contexto externo |
| Intermedio | **RAG de un solo paso** (retrieve → generate) | Contexto acotado (top-*k*) |
| Complejo / multi-hop | **RAG iterativo** (varios ciclos de retrieve–razonar) | Más tokens y más latencia, justificados |

La selección la opera un **clasificador** (LM más pequeño) entrenado para predecir el nivel de complejidad. Las etiquetas se obtienen de forma **automática** a partir de resultados predichos de modelos y sesgos inductivos de los datasets (no requieren anotación humana masiva de “complejidad”).

**Definición en una frase:** Adaptive-RAG es *routing* de consultas hacia la variante RAG (o no-RAG) más adecuada, equilibrando **exactitud** y **eficiencia**.

**Qué NO es:** no es un compresor de prompts tipo LLMLingua; no es un nuevo LLM; no es solo “mejorar el retriever”. Es un **controlador de política de retrieval**.

---

## 3. Conceptos previos necesarios

1. **RAG clásico** (`lewis2020retrieval`): retrieve + condition the generator.  
2. **RAG iterativo / multi-hop:** consultas que requieren varios saltos de evidencia (más caro).  
3. **No-retrieval / closed-book:** el LLM responde solo con parámetros; barato, pero fallible en hechos locales (ElMisio).  
4. **Complejidad de pregunta:** factoid simple vs. multi-documento / composición.  
5. **Trade-off eficiencia–calidad:** iterar siempre es costoso; nunca recuperar falla en conocimiento externo.  
6. **Self-RAG / CRAG** (`asai2024selfrag`, `yan2024crag`): familia “adaptativa/correctiva” cercana; Adaptive-RAG se distingue por el **enrutamiento por complejidad** con clasificador.  
7. **In-Context RALM / REPLUG:** muestran que se puede prependear documentos a un LM; Adaptive-RAG decide *cuántas veces* y *si* recuperar.

Sin el concepto de “no todas las consultas son iguales”, el paper parece solo un clasificador más.

---

## 4. Explicación detallada del trabajo

### 4.1 Problema que atacan

La literatura de RAG ofrece extremos:

- Métodos simples: overhead innecesario en preguntas triviales (recuperan siempre, inflan el prompt).  
- Métodos sofisticados/iterativos: necesarios para multi-hop, pero caros si se aplican a *todas* las queries.  
- La realidad de usuarios (y de un chatbot de trámites) es un **espectro** de complejidades, no dos buckets rígidos.

### 4.2 Idea central

1. Definir un conjunto de estrategias ordenadas por sofisticación (no-retrieval → single-step → iterative).  
2. Entrenar un **clasificador de complejidad** (LM pequeño).  
3. Etiquetar automáticamente: usar señales de si modelos más simples ya aciertan, o sesgos de datasets (p. ej. datasets multi-hop vs. single-hop).  
4. En inferencia: clasificar la query → ejecutar solo la estrategia elegida.

### 4.3 Por qué importa para tokens y costo

Cada documento recuperado y cada iteración **consumen tokens** de contexto (y llamadas a API). Adaptive-RAG argumenta que la adaptatividad mejora **eficiencia global** y **accuracy** frente a baselines que fijan una sola política, incluyendo otros enfoques de retrieval adaptativo.

### 4.4 Validación experimental (alto nivel)

- Datasets de open-domain QA que cubren múltiples complejidades.  
- Comparación contra baselines de RAG fijo y enfoques adaptativos previos.  
- Énfasis dual: no solo Exact Match / F1, sino también **eficiencia** (menos retrieval innecesario).

### 4.5 Lectura pedagógica para el AnteProyecto

Pensar Adaptive-RAG como un **semáforo** delante del pipeline:

- Verde (simple): “¿horario de atención?” → quizá no hace falta meter 8 chunks.  
- Amarillo: “¿requisitos del trámite X?” → RAG single-step.  
- Rojo (complejo): “comparar requisitos de A y B y excepciones” → iterativo / más evidencia.

Ese semáforo es exactamente el tipo de **estrategia de reducción de tokens por política**, no por compresión léxica.

---

## 5. Dónde incluirlo exactamente en el AnteProyecto

| Sección | Rol |
|---------|-----|
| **§5.4 Estrategias** (o subsección de estrategias adaptativas) | Presentar *routing* por complejidad como estrategia de ahorro de tokens/latencia. |
| **Enfoque TFC / metodología experimental** | Justificar variantes experimentales: baseline siempre-RAG vs. adaptativo. |
| **Complemento a Self-RAG / CRAG** | Familia de métodos que deciden *cuándo* y *cómo* recuperar. |
| **Caso ElMisio** | Ejemplos de trámites simples vs. consultas multi-documento. |

**Menos prioritario en:** §5.2 context window (salvo mención breve de que evitar retrieval reduce presión sobre la ventana).

**Párrafo modelo:**

> No todas las consultas del dominio ElMisio exigen el mismo volumen de contexto recuperado. Adaptive-RAG (Jeong et al., 2024) formaliza la selección automática entre ausencia de retrieval, RAG de un paso y RAG iterativo según la complejidad de la pregunta, ofreciendo un marco conceptual para estrategias que reducen tokens al evitar recuperación innecesaria en trámites simples.

---

## 6. Función que cumple

1. **Fundamenta la adaptatividad** como eje de diseño, no como detalle de implementación.  
2. **Conecta eficiencia y calidad:** ahorro de tokens sin renunciar a pipelines pesados cuando hacen falta.  
3. **Enriquece el relevamiento de estrategias** (§5.4 / objetivos): no solo summarization/pruning/LLMLingua, también *policy routing*.  
4. **Da criterios experimentales:** medir no solo calidad de respuesta, sino tasa de “no retrieval”, *k* medio, iteraciones medias.  
5. **Diálogo con Self-RAG/CRAG:** posiciona el AnteProyecto en la ola 2024 de RAG “inteligente”.

---

## 7. Relación con ElMisio y reducción de tokens

**Perfil de consultas ElMisio (hipótesis de diseño):**

- Alta proporción de preguntas **factuales simples** (“¿dónde presento X?”, “¿qué día vence?”).  
- Menor proporción de preguntas **comparativas / multi-hop** (varios reglamentos, excepciones, historial).

**Impacto en tokens:**

| Escenario | Sin Adaptive-RAG | Con lógica tipo Adaptive-RAG |
|-----------|------------------|------------------------------|
| FAQ simple | Siempre top-*k* chunks | Posible 0 chunks externos |
| Trámite estándar | top-*k* | top-*k* una vez |
| Consulta compleja | top-*k* insuficiente | Iterativo (más tokens, a cambio de calidad) |

**Reducción de tokens** aparece sobre todo en el **promedio** del tráfico: el costo de las consultas difíciles se diluye si las simples dejan de arrastrar contexto.

**Prototipo Python:** no es obligatorio reimplementar el clasificador del paper; se puede:

- Empezar con reglas heurísticas (longitud, presencia de “comparar”, multi-intent), o  
- Un clasificador ligero, o  
- Un LLM juez barato que etiquete complejidad antes de llamar a Groq/OpenAI con RAG completo.

La cita justifica la **idea**, no obliga a clonar el repo.

---

## 8. Matices, riesgos y decisión

### Matices

- Entrenado/evaluado en QA open-domain en inglés; ElMisio es dominio administrativo (posible *domain shift*).  
- Las etiquetas automáticas de complejidad introducen ruido; el clasificador puede equivocarse (falso “simple” → alucinación sin evidencia).  
- RAG iterativo **aumenta** tokens cuando se activa: el paper optimiza el *sistema*, no cada query individual.  
- Relación con costos de API: cada iteración es otra (o varias) llamadas.

### Riesgos

- Prometer “Adaptive-RAG implementado” en el prototipo sin alcance real → mejor citarlo como **marco conceptual / estrategia candidata**.  
- Confundirlo con compresión de prompts.  
- Usarlo para justificar *siempre* no-retrieval en ElMisio (peligroso: el conocimiento institucional no está en el LLM).

### Decisión recomendada

| Criterio | Recomendación |
|----------|----------------|
| ¿Incluir? | **Sí**, prioridad alta. |
| ¿Dónde? | §5.4 estrategias + metodología / ElMisio. |
| ¿Implementar tal cual? | Opcional; al menos discutir como estrategia de diseño. |
| Confianza | **Alta**. |
| Precaución | En dominio institucional, el modo “no-retrieval” debe ser **conservador**. |

**Veredicto:** citar. Es una de las mejores anclas 2024 para argumentar que **reducir tokens también es decidir cuándo no recuperar**.
