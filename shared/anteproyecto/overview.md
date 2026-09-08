# Resumen ejecutivo — Anteproyecto

**Título:** Comparación de estrategias de reducción de tokens en ChatBots basados en modelos de lenguajes extensos con RAG.

**Tipo:** Proyecto de Investigación (TFC) — Universidad Gastón Dachary, Ingeniería en Informática (año documental 2025).

**Autores:** Daniel Mauricio Velázquez · Isaac Lorenzo Terleski  
**Director (PDF):** Ing. Oscar Sebastian Marquez

## Problema

Los ChatBots con LLM + RAG consumen muchos tokens al inyectar documentos de la base de conocimiento en el prompt, elevando costo de API y latencia. Existen técnicas (Summarization, Semantic Pruning, xRAG, etc.) y frameworks automatizados (LangChain, AutoRAG, LlamaIndex, DSPy), pero faltan análisis comparativos rigurosos —sobre todo en escenarios gubernamentales locales en Argentina— para parametrizar, orquestar y auditar esas herramientas.

## Caso de aplicación

Base de conocimiento del ChatBot Ciudadano **“ElMisio”** (Silicon Misiones): información pública de trámites y servicios de organismos de Misiones en PDF (~8 documentos, ~33.481 palabras, ~45.000 tokens estimados).

## Enfoque

Investigación aplicada, exploratoria y comparativa. No se construye un ChatBot de producción: se usa un **prototipo de investigación** para aislar, parametrizar y evaluar bibliotecas/frameworks de optimización de contexto sobre el DataSet de ElMisio.

## Resultado esperado

Proponer la estrategia, configuración de biblioteca o combinación de herramientas más adecuada para ElMisio, con documentación metodológica replicable (métricas RAGAS + evaluación cualitativa A/B a ciegas + análisis de overhead/costo).

## Horizonte

Cronograma estimado: **26 semanas** (ver tablas del recurso).

Fuente: PDF del anteproyecto (ver `meta.yaml`).
