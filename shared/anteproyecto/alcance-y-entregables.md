# Alcance y entregables — Anteproyecto

Fuente: PDF, sección 3 (Alcance). Los entregables se listan como **derivados explícitos o implícitos** del documento; lo no dicho se marca pendiente.

## Alcance incluido

- Revisión conceptual y técnica de bibliotecas/frameworks de reducción de tokens en LLM+RAG, identificando qué se puede configurar/adaptar al caso.
- Análisis de configuraciones y combinaciones de herramientas aplicables; parámetros óptimos de ejecución.
- Recuperación y organización del DataSet de “ElMisio” (solo la información de su KB).
- Diseño y desarrollo de un prototipo en **Python** con flujo RAG básico e integración/parametrización modular de frameworks de optimización.
- Elaboración de una metodología de experimentación (obtención de resultados y documentación esperada).
- Ejecución de experimentos (comportamiento, overhead, eficacia).
- Documentación comparativa y análisis para identificar la mejor configuración o combinación.

## Alcance excluido

- Desarrollo desde cero de algoritmos de compresión de NLP (solo implementación/evaluación de soluciones existentes).
- ChatBot funcional completo para uso final o despliegue en producción.
- Interfaz de usuario o funcionalidades de interacción del ChatBot **de producto** (sí se contempla un entorno web de *evaluación* para testers — ver metodología).
- Modificación o ampliación del DataSet original más allá de la adaptación al prototipo.

## Entregables

| Entregable | Evidencia en PDF | Estado |
|------------|------------------|--------|
| Prototipo de experimentación RAG modular (Python) | Alcance + cronograma ítems 6–7 | explícito |
| Metodología de experimentación documentada | Objetivos + alcance | explícito |
| Entorno web de evaluación (backend + UI testers) | Fase 4 + cronograma ítem 8 | explícito |
| Resultados cuantitativos (RAGAS, tokens, latencia, ΔC) | Fase 3 | explícito |
| Resultados cualitativos (blind A/B, Likert) | Fase 4 | explícito |
| Análisis comparativo / documentación | Alcance + objetivos | explícito |
| Informe / memoria final del TFC | Cronograma ítems 12–13 | explícito |
| Catálogo formal de entregables con fechas de hito | No aparece como sección propia | pendiente_confirmacion |
| División de entregables por autor (Isaac/Mauricio) | No aparece | pendiente_confirmacion |

## Caso de datos

- KB pública ElMisio (PDFs institucionales); permiso del equipo de desarrollo.
- No requiere anonimización (información pública).
- Escalabilidad futura de la KB contemplada (altas/bajas/modificaciones de organismos y documentos).
