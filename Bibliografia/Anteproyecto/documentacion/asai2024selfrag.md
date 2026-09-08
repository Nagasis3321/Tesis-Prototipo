# asai2024selfrag — Self-RAG: Learning to Retrieve, Generate, and Critique through Self-Reflection

## 1. Identificación y cómo verificar que existe

| Campo | Valor |
|-------|-------|
| **Key BibTeX** | `asai2024selfrag` |
| **Título** | Self-RAG: Learning to Retrieve, Generate, and Critique through Self-Reflection |
| **Autores** | Akari Asai, Zeqiu Wu, Yizhong Wang, Avirup Sil, Hannaneh Hajishirzi |
| **Año** | 2024 |
| **Venue** | The Twelfth International Conference on Learning Representations (ICLR 2024) |
| **OpenReview** | [https://openreview.net/forum?id=hSyW5go0v8](https://openreview.net/forum?id=hSyW5go0v8) |
| **arXiv** | [2310.11544](https://arxiv.org/abs/2310.11544) |
| **DOI** | No DOI ACL típico; la citación canónica es ICLR 2024 vía OpenReview |

### Checklist de verificación

1. Abrir OpenReview `hSyW5go0v8` y confirmar aceptación en ICLR 2024.
2. Verificar arXiv `2310.11544` (preprint histórico; la versión citables es la de ICLR).
3. Confirmar autores (Asai et al.) y título exacto con “Self-Reflection”.
4. Cruzar con `referencias_adicionales.bib`.
5. Opcional: revisar materials / código enlazados desde OpenReview o el sitio del proyecto.

### Peer-reviewed vs preprint

**Peer-reviewed.** Aceptado en **ICLR 2024**. El arXiv es la vía de difusión previa; para el AnteProyecto citar como ICLR 2024 (como en el `.bib`).

**Confianza documental:** Alta.

---

## 2. Qué es (definición precisa)

### Qué ES

Self-RAG es un framework de **generación aumentada por recuperación con auto-reflexión**. El modelo no solo recupera y genera: aprende a emitir **tokens de crítica** (reflection tokens) que controlan:

- **Cuándo** recuperar (¿hace falta buscar evidencia?).
- **Qué tan relevante** es cada pasaje recuperado.
- **Si la generación está respaldada** por la evidencia (*faithfulness* / support).
- **Si la respuesta es útil** respecto a la consulta.

En la práctica, Self-RAG entrena un LM para intercalar generación de texto con decisiones de retrieval y evaluación, de modo que el sistema pueda **adaptar** el uso de contexto en lugar de siempre concatenar *top-k* pasajes.

### Qué NO es

- **No** es solo “RAG de Lewis et al. con un prompt mejor”: incorpora entrenamiento con señales de crítica.
- **No** es un compresor de tokens tipo LLMLingua (no su objetivo primario es acortar strings).
- **No** es únicamente un re-ranker (aunque la crítica de pasajes cumple un rol afín al filtrado).
- **No** garantiza ahorro de tokens en todos los casos: a veces recupera más; el ahorro aparece cuando **omite** retrieval innecesario o **descarta** pasajes irrelevantes.
- **No** es CRAG: CRAG corrige retrieval con evaluación externa y estrategias de refine/web; Self-RAG internaliza la crítica en el LM.

---

## 3. Conceptos previos necesarios

| Concepto | Definición operativa |
|----------|----------------------|
| **RAG** | Recuperar documentos/pasajes y condicionar la generación a ellos. |
| **Retriever** | Componente que dado un query devuelve *k* pasajes (denso, disperso o híbrido). |
| **Generador (LM)** | Modelo que produce la respuesta condicionada a query ± contexto. |
| **Always-retrieve vs adaptive retrieval** | Siempre buscar vs decidir según la necesidad de la pregunta. |
| **Reflection tokens / critique tokens** | Tokens especiales que codifican decisiones (retrieve, relevancia, support, utility). |
| **Self-reflection / self-critique** | El propio modelo evalúa evidencia y salida. |
| **Faithfulness / groundedness** | La respuesta no inventa; se apoya en el contexto. |
| **Relevance de pasaje** | ¿El fragmento ayuda a responder *esta* pregunta? |
| **Utility** | ¿La respuesta es útil/completa para el usuario? |
| **Hallucination** | Contenido no soportado por evidencia ni conocimiento confiable. |
| **Fine-tuning / instruction tuning** | Entrenar el LM con demostraciones que incluyen críticas. |
| **Token budget en RAG** | Cada pasaje recuperado suma tokens al prompt; filtrar = reducir. |
| **End-to-end vs pipeline modular** | Self-RAG tiende a acoplar decisiones en el LM; un prototipo API puede *inspirarse* sin replicar el training completo. |

Estos conceptos conectan Self-RAG con el eje del AnteProyecto: **no meter contexto de más**.

---

## 4. Explicación detallada del trabajo

### Motivación

El RAG clásico tiene dos fallas simétricas:

1. Recuperar siempre, incluso cuando el LM ya sabe responder (desperdicio de tokens y posible ruido).
2. Recuperar mal o recuperar pasajes irrelevantes y, aun así, forzar al generador a “usar” ese contexto (alucinación contextual o contradicciones).

Self-RAG propone que el modelo **aprenda políticas** de recuperación y crítica, no solo a copiar del contexto.

### Mecánica (explicación pedagógica)

1. Ante una pregunta, el modelo puede emitir una señal de tipo *Retrieve=Yes/No*.
2. Si recupera, observa uno o más pasajes y emite críticas de relevancia.
3. Genera segmentos de respuesta evaluando si están *supported* por la evidencia.
4. Al final (o en el proceso) estima utilidad, permitiendo reranquear o seleccionar mejores trayectorias.

El entrenamiento usa datos donde estas críticas están presentes como supervisión, de modo que en inferencia el modelo reproduce el comportamiento de “pensar cuándo buscar y qué creer”.

### Relación con reducción de tokens (lectura orientada a tesis)

Self-RAG no se vende como “prompt compressor”, pero **opera sobre el presupuesto de contexto**:

- *Retrieve=No* ⇒ no se inyectan chunks ⇒ ahorro directo.
- Descartar pasajes irrelevantes ⇒ menos tokens en el prompt.
- Generación más corta y anclada puede reducir también tokens de salida (efecto secundario).

Para ElMisio, el valor conceptual es **adaptatividad**: un trámite trivial (“¿qué es un CUIT?”) no debería cargar 8 chunks de PDFs provinciales.

### Limitación práctica para el prototipo del AnteProyecto

El paper asume control de entrenamiento del LM. El prototipo típico (LangChain + Groq/OpenAI) es **black-box**. Entonces Self-RAG se usa en el AnteProyecto como:

- **Marco teórico** de recuperación adaptativa y crítica.
- **Inspiración de diseño**: políticas heurísticas o un clasificador externo “¿necesito retrieval?” / “¿el chunk es relevante?” sin entrenar un Self-RAG completo.
- **Puente** hacia Adaptive-RAG (`jeong2024adaptive`) y CRAG (`yan2024crag`).

---

## 5. Dónde incluirlo exactamente en el AnteProyecto

### Sección de `main.tex` (prioridad)

1. **Enfoque / justificación TFC** o marco de **estrategias inteligentes de uso de contexto** (adaptabilidad ElMisio).
2. **§5.3 RAG / chunking** — al explicar límites del “siempre top-k”.
3. **§5.4 Estrategias** — como eje *adaptativo/crítico* complementario a Summarization, Semantic Pruning, xRAG, LongRAG (no reemplaza esas cuatro, las contextualiza).
4. Mención breve en **§5.5 / metodología de evaluación** si se discute faithfulness como criterio de crítica.

### Qué complementa

Complementa `lewis2020retrieval` (RAG base) mostrando una línea donde el LM **controla** el retrieval. Se relaciona con poda semántica (filtrar contexto) y con el problema de ruido que motiva reducción de tokens. Diálogo natural con CRAG y Adaptive-RAG.

### Texto sugerido

```latex
Si bien el paradigma RAG clásico \cite{lewis2020retrieval} concatena pasajes recuperados de forma sistemática, enfoques posteriores incorporan mecanismos de control sobre \emph{cuándo} recuperar y \emph{cómo} evaluar la evidencia.
Self-RAG \cite{asai2024selfrag} entrena al modelo para recuperar, generar y criticar mediante tokens de auto-reflexión, lo que permite omitir contexto innecesario o descartar pasajes poco pertinentes.
En el caso ElMisio, esta idea motiva políticas adaptativas de uso de contexto que reducen tokens al evitar retrieval indiscriminado en consultas simples sobre trámites.
```

### Refs existentes relacionadas

`lewis2020retrieval`, `liu2024lost`, `xu2024recomp`, `es2024ragas` (métricas de faithfulness/relevancia alineadas al espíritu de la crítica).

---

## 6. Función que cumple

1. **Fundamento teórico** de RAG adaptativo con autoevaluación.
2. **Argumento de diseño** para no fijar *k* ciego en el chatbot experimental.
3. **Puente conceptual** entre “calidad de retrieval” y “presupuesto de tokens”.
4. **Contraste** con compresión pura (LLMLingua): aquí se ahorra *decidiendo*, no solo *acortando strings*.

Función que **no** debe forzarse: presentar Self-RAG como si fuera un algoritmo de compresión extractiva ya implementable tal cual en el prototipo API.

---

## 7. Relación con ElMisio y reducción de tokens

El corpus de trámites de Misiones es heterogéneo: hay consultas que requieren un párrafo preciso (requisito de un formulario) y otras que son definiciones generales. Un pipeline “siempre recupera 5 chunks de ~500 tokens” puede inyectar 2.5k tokens por turno, muchos irrelevantes.

**Aportes concretos a ElMisio:**

| Situación ElMisio | Comportamiento inspirado en Self-RAG | Efecto en tokens |
|-------------------|--------------------------------------|------------------|
| Pregunta factual cubierta por el LM / FAQ corta | No recuperar | Ahorro fuerte |
| Pregunta sobre un trámite específico | Recuperar + criticar relevancia de pasajes | Ahorro selectivo |
| Pasajes contradictorios o genéricos | Marcar bajo support / baja relevancia | Evita inflar el prompt con ruido |
| Respuesta final | Preferir trayectoria con alta utilidad y soporte | Mejor calidad sin más contexto |

**Relación con ~45k tokens:** Self-RAG no “resume el corpus”; actúa en **tiempo de consulta** sobre cuánto del índice entra al prompt. Es ortogonal y complementario a RAPTOR/LLMLingua-2.

**Experimentos sugeribles (sin exigir implementación plena):**

- Baseline RAG fixed-*k*.
- Variante con gate “¿retrieve?” (clasificador o heurística).
- Variante con filtro de chunks por score de relevancia (proxy de critique).
- Métricas: tokens promedio/consulta, RAGAS, Likert.

---

## 8. Matices, riesgos y decisión

### Decisión recomendada

**Incluir con matiz.**

Incluir en marco teórico / estrategias adaptativas; **matizar** que la réplica fiel exige fine-tuning, mientras el AnteProyecto puede adoptar solo la *política* (adaptatividad + crítica).

### Confianza

**Alta** (ICLR 2024, OpenReview y arXiv verificables).

### Matices y riesgos

| Riesgo | Mitigación en el texto del AnteProyecto |
|--------|-----------------------------------------|
| Overclaim de implementación | Decir “inspirado en Self-RAG”, no “implementamos Self-RAG completo”, si no hay training. |
| Costo de reflexión | Más pasos de inferencia pueden subir latencia; el ahorro de tokens no siempre baja el wall-clock. |
| Dominio administrativo en español | Las críticas aprendidas en benchmarks abiertos pueden no transferir; validar con jueces humanos. |
| Confusión con evaluación RAGAS | RAGAS mide; Self-RAG decide/actúa. Son capas distintas. |
| Relación con CRAG | No presentarlos como sinónimos; uno internaliza crítica, el otro corrige retrieval con pipeline. |

### Cuándo sería solo “Opcional”

Si el AnteProyecto restringe §5.4 estrictamente a las cuatro estrategias nominadas (Summarization, Semantic Pruning, xRAG, LongRAG) sin discusión de adaptatividad. Aun así, una cita en §5.3 sigue siendo valiosa.

### Frase de cierre

> Usar `asai2024selfrag` para decir: “además de comprimir, se puede ahorrar tokens enseñando (o simulando) cuándo recuperar y qué evidencia aceptar; en ElMisio eso ataca el retrieval indiscriminado”.
