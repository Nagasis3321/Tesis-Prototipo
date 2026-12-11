# Técnica: summarization (resumir el contexto)

Se usa en: C-RS, C-ST, C-RST, C-PS.

## Al nivel más simple

Hay dos familias que el TFC no debe mezclar:

1. **Extractivo:** elige oraciones enteras del PDF y las copia. Como un humano que marca con resaltador. RECOMP extractivo (Xu, ICLR 2024).
2. **Abstractivo:** escribe un párrafo nuevo (BART, o un LLM). Puede fundir “turno web” de un PDF con “turno presencial” de otro y **inventar** un requisito que nadie publicó.

En trámites institucionales el extractivo es más seguro. El abstractivo comprime más y alucina más. Wang EMNLP 2024 recomienda RECOMP en RAG *si* se puede; el prototipo hoy nombra un solo id `summarization`.

## Qué entra y qué sale

- Entra: chunks + pregunta (RECOMP es query-aware: resume *para esa* pregunta, no un resumen genérico del PDF).
- Sale: un texto de ~`max_tokens` (default 256).
- `requires_query`: sí.

Analogía extractiva: índice de citas literales. Analogía abstractiva: un compañero que “te lo cuenta” — útil en clase, peligroso si el ciudadano necesita la fecha exacta.

## Cómo lo hace (lógica)

**Extractivo:** puntúa oraciones respecto de la pregunta; toma las top hasta el presupuesto. Fidelidad alta.

**Abstractivo:** encoder-decoder (BART Lewis ACL 2020) genera tokens nuevos. Compresión fuerte; faithfulness baja en cláusulas legales.

Si **antes** corre un rerank (C-RS, C-RST), el resumen solo ve PDFs ya filtrados: menos fusión cruzada. Si el pruning corre **antes** (C-PS), el resumen trabaja sobre un texto ya agujereado: peor y más lento. Evitar C-PS.

## Resultados que da

~256 tokens (~19×). Calidad 2/5 sola; 3/5 si hay rerank previo. Tiempo S5 ~350 ms (extractivo) a ~800 ms+ (abstractivo). Groq rápido (prompt corto). Total ~1,2–1,3 s.

Truncate **después** de un resumen de 256 tok (C-ST, C-RST) casi nunca recorta: el cap de 1 200 caracteres es más holgado. Redundante como ahorro; solo sirve de seguro.

## Costo

- Implementación: media-alta. Un modelo seq2seq o el extractor RECOMP. Más pesado que truncate; comparable a rerank+lingua en ops.
- Un solo modelo shared para C-RS, C-ST, C-RST, C-PS.
- En ElMisio: preferir extractivo; documentar en C3 si el id `summarization` es extractivo o abstractivo. No dejarlo ambiguo en el informe.

## En el prototipo

Id: `summarization`. Default C3: `max_tokens=256`, `backend=offline`
(extractivo query-aware, scorer trámite + hechos). Cumple el veredicto
«preferir extractivo en trámites». `backend=library` (DistilBART-EN) queda
como experimento opcional; en español suele degenerar y cae al extractivo.
Id hermano `recomp` = extractivo Xu con rebuild multi-chunk. Ancla teórica:
RECOMP extractivo (camino oficial) + BART abstractivo (lateral).
