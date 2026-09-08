# shi2024replug — REPLUG: Retrieval-Augmented Black-Box Language Models

## 1. Identificación y cómo verificar que existe

| Campo | Valor |
|-------|--------|
| **Key BibTeX** | `shi2024replug` |
| **Título** | REPLUG: Retrieval-Augmented Black-Box Language Models |
| **Autores** | Weijia Shi, Sewon Min, Michihiro Yasunaga, Minjoon Seo, Richard James, Mike Lewis, Luke Zettlemoyer, Wen-tau Yih |
| **Venue** | NAACL 2024 (Long Papers) |
| **Páginas** | 8371–8384 |
| **Lugar** | Mexico City, Mexico |
| **DOI** | 10.18653/v1/2024.naacl-long.463 |
| **Anthology** | https://aclanthology.org/2024.naacl-long.463/ |
| **PDF** | https://aclanthology.org/2024.naacl-long.463.pdf |
| **Código** | https://github.com/swj0419/REPLUG |
| **Tipo** | Artículo peer-reviewed (NAACL 2024) |

**Cómo verificar que existe:**

1. Entrar a ACL Anthology con el ID `2024.naacl-long.463`.  
2. Confirmar abstract: LLM como **caja negra**, retrieval **sintonizable**, documentos **prepended** al input.  
3. Verificar DOI y páginas del proceedings.  
4. Contrastar con el entry `@inproceedings{shi2024replug}` en `referencias_adicionales.bib`.  
5. Revisar el repositorio GitHub asociado al paper.

**Nota de naming:** “REPLUG” se usa de forma estable en título y abstract; citar como Shi et al. (2024).

---

## 2. Qué es (definición precisa)

**REPLUG** es un marco de *retrieval-augmented language modeling* que trata al **modelo de lenguaje como una caja negra** (*black-box LM*) y lo aumenta con un **retriever ajustable**, **sin modificar** la arquitectura ni los pesos del LM.

Propiedades definitorias:

1. **Frozen LM:** no hay fine-tuning del generador; no se agregan capas de cross-attention especiales al estilo de algunos RALM “white-box”.  
2. **Prepend de documentos:** los pasajes recuperados se anteponen al input (contexto in-context).  
3. **Retriever tuneable:** el componente que sí se puede entrenar/adaptar es el retrieval; incluso se puede **supervisar con señales del LM** para que recupere documentos que mejoren las predicciones del propio modelo.  
4. **Aplicabilidad universal:** el diseño “se puede aplicar a cualquier LM existente”, incluyendo APIs.

**Resultados destacados (según abstract):** mejoras relevantes en language modeling con GPT-3 (175B) y en MMLU few-shot con Codex, tras tunear el retriever.

**Qué NO es:** no es un tutorial de LangChain; no es compresión de tokens; no es fine-tuning de LoRA del LLM. Es la **justificación académica** del patrón “API + retrieval externo”.

---

## 3. Conceptos previos necesarios

1. **Black-box vs white-box LM.** Black-box: solo acceso a input/output (APIs). White-box: gradientes, pesos, arquitectura interna.  
2. **RAG / RALM** (`lewis2020retrieval`, `guu2020realm`, `ram2023incontext`): condicionar generación en documentos externos.  
3. **In-context learning / prepend:** meter evidencia en el prompt en lugar de fusionarla con módulos nuevos.  
4. **Retriever denso:** embeddings + ANN; puede entrenarse o adaptarse mientras el LM permanece fijo.  
5. **Ensemble / múltiples documentos:** REPLUG discute cómo combinar evidencia de varios docs con un LM congelado (prepend + agregación de likelihoods en el paper).  
6. **APIs comerciales:** Groq, OpenAI — el caso de uso exacto del prototipo del AnteProyecto.

Sin distinguir black-box/white-box, REPLUG parece “otro RAG más”.

---

## 4. Explicación detallada del trabajo

### 4.1 Motivación

Muchos RALM previos **modifican** el LM (cross-attention a documentos, entrenamiento conjunto). Eso:

- Complica el despliegue.  
- Es **imposible** con GPT-3/Codex vía API.  
- Impide reutilizar LMs propietarios de frontera.

REPLUG pregunta: ¿podemos obtener beneficios de retrieval **sin tocar** el LM?

### 4.2 Diseño

- Recuperar documentos relevantes con un retriever.  
- Anteponerlos al contexto del LM congelado.  
- Opcionalmente, **ajustar el retriever** usando al LM como fuente de supervisión (documentos que mejoran la probabilidad de la continuación correcta / la tarea).  
- Evaluar en language modeling y en benchmarks de conocimiento (p. ej. MMLU few-shot).

### 4.3 Por qué es “simple pero potente”

La simplicidad es una *feature*: el mismo patrón escala a LMs de cientos de billones de parámetros accesibles solo por API. El paper muestra que, aun así, hay margen para que el retriever se especialice al LM concreto (no es solo BM25 genérico).

### 4.4 Relación con In-Context RALM (Ram et al., 2023)

Ambos enfatizan **prepend sin modificar el LM**. Diferencias de énfasis:

| | Ram et al. (In-Context RALM) | Shi et al. (REPLUG) |
|--|------------------------------|---------------------|
| Foco | Formalizar/demostrar ganancias de RALM in-context con retrievers off-the-shelf y ranking especializado | Black-box a escala (GPT-3/Codex) + retriever tuneable supervisado por el LM |
| Mensaje para el AnteProyecto | Base teórica del diseño modular | Justificación explícita de APIs + retrieval |

Conviene citar **ambos**: Ram como formalización; REPLUG como evidencia en LMs black-box de frontera.

### 4.5 Lectura para un prototipo LangChain

El diagrama mental:

```text
Usuario → Retriever (FAISS/E5/DPR) → top-k docs
                ↓
        Prompt = docs ⊕ pregunta ⊕ instrucciones
                ↓
        LLM API (Groq/OpenAI) [congelado]
```

Eso *es* el espíritu REPLUG/In-Context RALM, aunque el prototipo no reentrene el retriever con likelihoods del LM.

---

## 5. Dónde incluirlo exactamente en el AnteProyecto

| Sección | Uso |
|---------|-----|
| **§6 Herramientas** | Justificar Groq/OpenAI como generadores caja negra + retrieval local. |
| **§5.3 RAG (arquitectura del prototipo)** | Contraste: RAG “integrado” vs. RAG “prepend a API”. |
| **Metodología** | Explicar por qué no se fine-tuneará el LLM del experimento. |
| Junto a `ram2023incontext`, `chase2022langchain` | Tríada: teoría RALM in-context + evidencia black-box + orquestación práctica. |

**Párrafo modelo:**

> El prototipo experimental adopta un esquema de recuperación aumentada compatible con modelos de lenguaje accesibles solo por API. REPLUG (Shi et al., 2024) demuestra que es posible mejorar LMs de caja negra anteponiendo documentos recuperados y adaptando el retriever, sin modificar los pesos del generador, lo que respalda el diseño basado en Groq/OpenAI y un índice FAISS externo orquestado con LangChain.

---

## 6. Función que cumple

1. **Legitima académicamente** el uso de APIs comerciales en un estudio serio de RAG.  
2. **Separa concerns:** retrieval entrenable vs. generador congelado.  
3. **Puente** entre papers fundacionales (REALM/RAG) y el stack 2024–2026 de producto.  
4. **Anticipa límites:** si el LM es black-box, las estrategias de reducción de tokens deben actuar **sobre el prompt/contexto recuperado**, no sobre capas internas.  
5. **Refuerza modularidad** del experimento (intercambiar compresores, *k*, embeddings sin reentrenar el LLM).

---

## 7. Relación con ElMisio y reducción de tokens

**ElMisio + APIs:**

- El conocimiento de trámites vive en PDFs locales → **debe** recuperarse.  
- El generador es externo → patrón black-box.  
- Cada token de contexto recuperado **cuesta** (latencia + $ + riesgo Lost in the Middle).

**Cómo ayuda REPLUG al eje de reducción de tokens:**

- Deja claro que el “campo de batalla” es el **contexto prepended**.  
- Motiva estrategias *externas* al LLM: bajar *k*, re-rankear, comprimir, Adaptive-RAG, semantic pruning.  
- Si se adaptara el retriever “al estilo REPLUG”, el objetivo sería recuperar **menos pero mejores** documentos (misma idea de eficiencia).

**Qué no resolverá REPLUG solo:** no comprime el texto; un prepend ingenuo de muchos docs **aumenta** tokens. Por eso en el AnteProyecto se combina con §5.4 (estrategias de reducción).

---

## 8. Matices, riesgos y decisión

### Matices

- Experimentos con GPT-3/Codex: costos y modelos distintos a Groq/OpenAI actuales, pero el **patrón** se mantiene.  
- Tunear el retriever con supervisión del LM es avanzado; el prototipo puede citar REPLUG sin implementar esa fase.  
- Ensamblar múltiples documentos puede multiplicar llamadas o contextos → tensión con reducción de tokens.  
- Privacidad: enviar documentos institucionales a APIs (aspecto ético/legal del AnteProyecto, no del paper).

### Riesgos

- Citar REPLUG como si el prototipo “fuera REPLUG completo”. Mejor: “arquitectura alineada al paradigma REPLUG/In-Context RALM”.  
- Ignorar que más retrieval ≠ mejor si satura la ventana (`press2022alibi`, `liu2024lost`).

### Decisión recomendada

| Criterio | Recomendación |
|----------|----------------|
| ¿Incluir? | **Sí**, esencial para §6. |
| Confianza | **Alta**. |
| Par con | `ram2023incontext` (casi obligatorio). |
| Implementación mínima viable | Prepend + FAISS + API; tuning tipo REPLUG = futuro trabajo. |

**Veredicto:** incluir. Es la cita que “explica” por qué el chatbot experimental puede ser científicamente interesante **sin** entrenar un LLM propio.

---

## Anexo A — Checklist de redacción en el AnteProyecto

Al insertar `shi2024replug` en el texto, conviene verificar:

1. ¿Se menciona explícitamente el carácter **black-box** del LLM?  
2. ¿Se aclara que el prototipo hace **prepend** (o inyección equivalente en el prompt) y no fine-tuning?  
3. ¿Se evita afirmar que se reentrena el retriever “como en REPLUG” si eso no está en el alcance?  
4. ¿Queda enlazado con `ram2023incontext` (teoría) y `chase2022langchain` (orquestación)?  
5. ¿Se conecta con la necesidad de **reducir** el contexto prepended (§5.4)?

Si las cinco respuestas son sí, la cita está bien integrada.

---

## Anexo B — Glosario mínimo del paper

| Término | Significado breve |
|---------|-------------------|
| Black-box LM | Solo se observa entrada/salida; sin gradientes ni pesos |
| Prepend | Anteponer documentos recuperados al prompt |
| Tuneable retriever | El retrieval sí puede adaptarse; el LM no |
| Ensemble de documentos | Combinar evidencia de varios pasajes con el LM congelado |
| API setting | Escenario donde el generador es un servicio externo |

Este glosario puede copiarse (adaptado) a una nota al pie o a un recuadro del marco teórico si el director lo sugiere.

