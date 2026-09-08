# Stack y tecnologías — Anteproyecto

Fuente: PDF, sección 6 (Herramientas a utilizar). También se citan frameworks en problemática/marco teórico.

## Lenguajes y entornos

| Tecnología | Uso según anteproyecto |
|------------|------------------------|
| Python 3.11+ | Prototipo de experimentación y pruebas |
| Visual Studio Code | IDE principal |

## Bibliotecas y frameworks

| Tecnología | Uso |
|------------|-----|
| LangChain | Flujo RAG, embeddings, retrievers, mensajes al LLM |
| Groq API / OpenAI API | Ejecución del modelo de lenguaje a evaluar |
| PyPDF2 | Extracción/preprocesamiento del DataSet ElMisio |
| FAISS | Indexación vectorial y recuperación de chunks |
| Pandas | Procesar/estructurar métricas |
| Matplotlib | Visualización de resultados |
| RAGAS | Evaluación cuantitativa automatizada (reference-free) |

## Frameworks / orquestadores citados (marco teórico / problemática)

Mencionados como estado del arte a relevar/evaluar (no necesariamente todos se implementarán):

- AutoRAG
- LlamaIndex
- DSPy
- Context Compressors de LangChain

Estado de selección final: **pendiente_confirmacion** (depende del relevamiento y análisis de adaptabilidad).

## Infraestructura

| Componente | Uso |
|------------|-----|
| VPS en Hostinger | Pruebas repetitivas y recolección de métricas |
| Repositorio en GitLab | Control de versiones, CI/CD, trazabilidad, integración modular |

## Nota vs `main.tex`

El LaTeX auxiliar menciona TeXStudio además de VS Code; el PDF solo detalla Visual Studio Code en §6.1. Se prioriza el PDF.
