# Técnica: pruning (poda de frases, sin reescribir)

Se usa en: C-RP, C-PT, C-RPT, C-PL, C-RPm, C-PS.

## Al nivel más simple

El truncado corta por el final del *bloque*. El pruning recorre el texto **por oraciones** (o por tokens) y tira las que aportan poca información: encabezados, “el interesado deberá…”, repeticiones legales. Las frases que quedan se pegan **en el orden original**. No inventa un horario nuevo. Si borra de más, puede volar exactamente el número de mesa.

Analogía: un marcador que tacha el relleno y deja las fechas, sedes y requisitos.

## Qué entra y qué sale

- Entra: chunks + pregunta (en Selective Context / LLMLingua-1 la pregunta ayuda a saber qué es “importante”).
- Sale: los mismos chunks, más cortos. Palabras que quedan son **subcadenas del original** (extractivo).
- `keep_ratio=0.5` → se apunta a dejar la mitad de los tokens.
- `requires_query`: sí en el catálogo ElMisio.

No reordena documentos. Si el chunk 3 era irrelevante entero, el pruning igual le dejará un 50 % de frases vacías de trámite. Por eso suele ir **después** de un rerank (C-RP, C-RPT).

## Cómo lo hace (lógica)

Familia del diagrama: *semantic pruning* (Li 2023 Selective Context; Jiang 2023 LLMLingua-1).

1. Partir en unidades (oración o token).
2. Puntuar cada unidad: autoinformación / perplejidad de un LM chico, o solapamiento con la pregunta.
3. Ordenar de menos a más informativa y borrar hasta cumplir `keep_ratio`.
4. Reconstruir el texto con lo que sobrevivió, en orden.

Jha et al. 2024: el pruning **a nivel token** a menudo pierde frente a métodos extractivos de oraciones. En trámites, preferir oración completa (no dejar “el día 1” sin el mes).

## Resultados que da

Sobre 4 800 tok, `keep=0.5`: ~2 400 tok (2×). `keep=0.7` (C-RPm): ~2 800 tok, más seguro.

Calidad esperada alta (4/5) *si* no borra un dato literal. Peor que identity, mejor que truncate ciego en PDFs donde el dato útil está al final.

Tiempo S5: cientos de ms (LM chico). Groq después sigue viendo un prompt mediano → tiempo total ~1,5–1,9 s si no hay truncate detrás.

## Costo

- Implementación: media. Lib Selective Context o un scorer de oraciones. No hace falta Groq.
- Procesamiento: más caro que truncate y parecido o mayor que LLMLingua-2 (aquel está destilado a un encoder chico).
- Shared: **un** `PruningTechnique(keep_ratio)`. C-RP usa 0.5, C-RPm usa 0.7. Misma clase.

## En el prototipo

Id: `pruning`. Default `keep_ratio=0.5`, `scorer=semantic`, `backend=library`.
Motor extractivo (`modules/pruning/engine.py`): parte en oraciones, puntúa
similitud con la query (coseno MiniLM = mismo checkpoint ElMisio S3/S4),
conserva hasta `keep_ratio` de tokens y reconstruye en orden original.
Fallback sin pesos: `overlap_lexical` (`backend=offline` o `scorer=overlap`).
vs Li 2023: el paper usa autoinformación de un LM; el anteproyecto define
poda por similitud semántica con la consulta — ver `modules/pruning/NOTES.md`.
No confundir con `llmlingua2` (otro id, Pan 2024).
