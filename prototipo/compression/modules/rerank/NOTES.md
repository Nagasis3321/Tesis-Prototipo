# NOTES — `rerank` (TFC ElMisio / S5)

Id de catálogo: `rerank`. Motor: `RerankEngine.apply`. Fachada: `RerankTechnique`.
Loader paper: `modules/rerank/library.py` (`score_pairs_cross_encoder`).

## Qué ES

Re-ranking de **candidatos ya recuperados** (S4). Lee la pregunta y cada chunk, asigna un score, **reordena** y **recorta la cantidad** de documentos a `top_n`. El texto interno de cada chunk que sobrevive queda **intacto**.

Familia `rerank`, unidad `chunk`, `requires_query=true`, extractivo.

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

## Backends (paper vs CI)

| Backend | Qué hace | Cuándo |
|---------|----------|--------|
| **`library`** (paper-faithful) | `sentence_transformers.CrossEncoder` sobre pares `(query, chunk)`. Default: `cross-encoder/mmarco-mMiniLMv2-L12-H384-v1` (multilingual mMARCO, útil en español). Override: param `model` / `model_name` o env `RERANK_CROSS_ENCODER_MODEL`. | Tesis, compare, C-RL YAML |
| **`offline`** (fallback / CI) | `overlap_score` (default) o `scorer=bow` / `tramite`. Determinista, sin pesos. | Suite, Docker liviano, LongLLMLingua coarse sin deps |

Si `backend=library` y faltan deps, el peso no está en caché local, o falla la inferencia → **cae a offline** con warning explícito. No se fuerza descarga en CI (`local_files_only` salvo `RERANK_ALLOW_DOWNLOAD=1`).

ColBERT MaxSim **no** está implementado; el id sigue siendo `rerank`.

## Encaje ElMisio (5–7 docs)

El híbrido S4 ya entrega ~5–7 fragmentos de trámites (RENAPER, rentas, FAQ). Un reranker puede bajar a 3–5 de mayor precisión **antes** de Groq.

- `top_n=5` sobre 6 chunks de ~800 tok → ~4 000 tok (ratio ~1,2×).
- `top_n=3` → ~2 400 tok.
- Riesgo: pregunta que necesita **dos** organismos (DNI + turno municipal). `top_n=3` puede tirar el segundo PDF.

No entra a FAISS otra vez. El decorator de producto (`RerankingRetriever`) es el patrón equivalente en el pipeline grande; S5 no lo reimplementa.

## Costo

| | Offline | Library / CrossEncoder |
|--|---------|------------------------|
| Dependencias | cero | `sentence-transformers` + ~100–400 MB |
| Latencia / consulta | despreciable (5–7 textos) | ~80–150 ms CPU |
| Calidad | lexical; falla en sinónimos | cerca del paper; mejor para trámites parafraseados |
| Carga | nada | una vez en memoria (`library._CACHE`) |

Groq no interviene. El costo extra es **antes** de S6.

## Contrato del motor (no romper)

`RerankEngine.apply(TechniqueInput) -> TechniqueOutput` lo reusan:

- secuencias YAML (`rerank_then_llmlingua2` / C-RL, C-RT, C-RP, …);
- `LongLLMLinguaEngine` (paso coarse: `RerankEngine().apply(...)`).

Params: `top_n` (default 7), `backend` (`offline` \| `library`), `scorer` (solo offline: `overlap` \| `bow` \| `tramite`), `model` (CrossEncoder HF id).

Metadata: `rerank_score` en cada chunk conservado, más el sello `s5_*`.
Extras: `backend`, `requested_backend`, `scorer`, `model` (si library).

## Tests

- `prototipo/tests/test_s5_rerank.py` — top_n, texto intacto, scorer bow, library fallback, gap offline.
- `prototipo/tests/test_s5_sequences.py` — C-RL carga y comprime; orden de pasos.
