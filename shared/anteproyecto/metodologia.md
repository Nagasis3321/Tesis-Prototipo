# Metodología — Anteproyecto

Fuente: PDF, secciones 6.4, 6.4.1, 6.4.2 y marco teórico relacionado (5.6–5.8).

## Enfoque general

Investigación **experimental comparativa**, estructurada en fundamentación, desarrollo y validación. El documento describe **cuatro fases** operativas (aunque el encabezado habla de tres bloques conceptuales: fundamentación, desarrollo y validación).

## Fase 1 — Fundamentación (búsqueda sistemática)

- Búsqueda sistemática en IEEE Xplore, ACM Digital Library y Springer.
- Cadenas de consulta normalizadas con operadores booleanos.
- Restricción temporal: publicaciones desde **2023** (estado del arte reciente).
- Categorizar estrategias (p. ej. semantic pruning, prompt compression) bajo criterios de calidad y relevancia empírica.

## Fase 2 — Experimentación (prototipo)

- Prototipo funcional en **Python** con flujo RAG estandarizado.
- Cada técnica/herramienta como **módulo independiente**.
- Mismo DataSet (ElMisio) y mismo set de queries de prueba para comparabilidad y replicabilidad.

## Fase 3 — Evaluación cuantitativa y recolección de métricas

Automatización sobre un Test Dataset con escenarios de complejidad sobre la KB de ElMisio.

### Indicadores RAGAS

- **Faithfulness** (fidelidad / alucinaciones vs. contexto inyectado)
- **Answer Relevancy** (similitud coseno consulta vs. preguntas invertidas)
- **Context Precision** (orden y densidad de relevancia de chunks)

### Auditoría de eficiencia / costo

- Conteo de tokens de entrada (prompt) y salida (completion); % de compresión
- Latencia y overhead: \(T_{total}\), \(T_{comp}\), \(T_{inf}\)
- Ahorro financiero neto \(\Delta C = C_0 - C_{comp}\) (tarifas oficiales de APIs; ponderar costo de modelos auxiliares)

## Fase 4 — Evaluación cualitativa y pruebas de aceptación

- Protocolo **Blind Test** + **A/B**.
- Entorno web remoto para testers:
  - Visualización de la base de conocimiento de ElMisio
  - Caja de chat (preguntas libres o guiadas)
  - Backend ejecuta técnicas en paralelo / selección; respuestas simultáneas **sin revelar** la técnica
  - Tester elige la mejor respuesta y vota métricas
- Perfil de evaluadores (no solo equipo ElMisio): dominio local misionero, capacidad de contrastar con KB, diversidad de consultas.
- Puntuación:
  1. Selección forzada / ranking relativo (p. ej. entre tres respuestas)
  2. Escala Likert (p. ej. 1–5) o variables de calidad (“fidelidad a la KB”, “fluidez”)

## Estrategias / herramientas mencionadas en marco teórico

- Summarization, Semantic Pruning, xRAG / Cross-encoder re-ranking, LongRAG
- Frameworks/orquestadores: AutoRAG, DSPy, Context Compressors de LangChain (entre otros citados)
