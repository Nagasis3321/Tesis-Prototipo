# NOTES — `rerank` (TFC ElMisio / S5)

Id de catálogo: `rerank`. Motor: `RerankEngine.apply`. Fachada: `RerankTechnique`.

## Qué ES

Re-ranking de **candidatos ya recuperados** (S4). Lee la pregunta y cada chunk, asigna un score, **reordena** y **recorta la cantidad** de documentos a `top_n`. El texto interno de cada chunk que sobrevive queda **intacto**.

Familia `rerank`, unidad `chunk`, `requires_query=true`, extractivo, `backend=offline`.

Anclas bibliográficas:

- `nogueira2019passage` — BERT como **cross-encoder** sobre el par *(consulta, pasaje)*.
- `khattab2020colbert` — **late interaction** (MaxSim token a token). Misma idea de “reordenar”, otro motor.

En ElMisio el id es uno: `rerank`. El YAML no elige el paper; el motor se enchufa acá.

## Qué NO ES

| Confusión | Por qué no |
|-----------|------------|
| **xRAG** (`cheng2024xrag`) / ICAE | Esos comprimen a embeddings para el LLM. Rerank sigue siendo texto + `CandidateSet`. |
| **Retriever FAISS / BM25** | No re-busca en el índice. Solo reordena lo que S4 ya trajo. |
| **Pruning / RECOMP / LLMLingua** | No tacha oraciones ni tokens *dentro* del chunk. |
| **Ahorro de tokens si `top_n = k`** | Si S4 entregó 7 y `top_n=7`, solo cambia el orden. Ratio ≈ 1×. Por eso casi nunca va solo: después truncate, pruning o LLMLingua-2. |

## Gap vs paper (obligatorio)

El prototipo **no** ejecuta BERT cross-encoder ni ColBERT.

| Paper | Qué haría | Qué hay hoy |
|-------|-----------|-------------|
| Nogueira & Cho 2019 | `[CLS] query [SEP] passage [SEP]` → score BERT | `overlap_score`: fracción de términos de la query (sin stopwords) que aparecen en el chunk |
| Khattab & Zaharia 2020 | embeddings por token + MaxSim | no implementado |

Param `scorer=overlap|bow` (default `overlap`). `bow` es coseno de bolsa de palabras (`bow_cosine`), sigue siendo léxico, no un transformer.

`backend=offline` ahora. `backend=library` **sería** un `CrossEncoder` de HuggingFace más adelante (p. ej. `cross-encoder/ms-marco-MiniLM-L-6-v2`). Hoy no se descarga: si alguien pide `library`, el motor avisa y cae a offline.

## Encaje ElMisio (5–7 docs)

El híbrido S4 ya entrega ~5–7 fragmentos de trámites (RENAPER, rentas, FAQ). Un reranker puede bajar a 3–5 de mayor precisión **antes** de Groq.

- `top_n=5` sobre 6 chunks de ~800 tok → ~4 000 tok (ratio ~1,2×).
- `top_n=3` → ~2 400 tok.
- Riesgo: pregunta que necesita **dos** organismos (DNI + turno municipal). `top_n=3` puede tirar el segundo PDF.

No entra a FAISS otra vez. El decorator de producto (`RerankingRetriever`) es el patrón equivalente en el pipeline grande; S5 no lo reimplementa.

## Costo: HF futuro vs offline ahora

| | Offline (hoy) | Library / CrossEncoder (después) |
|--|---------------|----------------------------------|
| Dependencias | cero (sin Docker, sin pesos) | `sentence-transformers` + ~100–400 MB |
| Latencia / consulta | despreciable (sets de 5–7 textos) | ~80–150 ms CPU sobre 5–7 pasajes |
| Calidad | lexical; falla en sinónimos (“documento” ≠ “DNI”) | cerca del paper; mejor para trámites parafraseados |
| Carga | nada | una vez en memoria; lo reusan YAML y LongLLMLingua |

Groq no interviene. El costo extra es **antes** de S6.

## Contrato del motor (no romper)

`RerankEngine.apply(TechniqueInput) -> TechniqueOutput` lo reusan:

- secuencias YAML (`rerank_then_truncate`, C-RL, C-RP, …);
- `LongLLMLinguaEngine` (paso coarse: `RerankEngine().apply(...)`).

Params del motor: `top_n` (default 7; único default del catálogo, para no ensuciar el `params.steps` de las YAML), `scorer` (`overlap` \| `bow`, default overlap en el engine), `backend` (`offline`).

Metadata: `rerank_score` en cada chunk conservado, más el sello `s5_*`.

## Tests

- `prototipo/tests/test_s5_techniques.py` — fixture DNI/tax/faq, `top_n=1` → id `dni`.
- `prototipo/tests/test_s5_rerank.py` — score, texto intacto, scorer bow, `apply` estable, gap offline.
