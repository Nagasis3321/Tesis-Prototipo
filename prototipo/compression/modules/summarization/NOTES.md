# Summarization — condensación query-aware (familia summarize)

Motor: `engine.py`. Fachada: `techniques/summarization.py` (`method_id=summarization`).
**No** es alias de `recomp`. RECOMP extractivo vive en `modules/recomp/` y
conserva su id intacto.

Anclas: `xu2024recomp` (extractivo, camino C3) y contraste con `lewis2020bart`
(abstractivo DistilBART, experimento opcional). Docs de diseño:
`tecnica-summarization.md`, combinación C-RS (`04-C-RS_rerank-summarization`).

---

## 1. Qué ES

Resumen *para esa pregunta* sobre el top-k (o el top_n que dejó el rerank
en C-RS). Familia `summarize`.

| Backend | Qué hace | `s5_extractive` | Uso |
|---------|----------|-----------------|-----|
| **`offline`** (**default C3**) | Copia oraciones útiles (scorer trámite + hechos) ≤ `max_tokens` | `true` | Campaña / compare / C-RS |
| **`library`** (opcional) | Seq2seq DistilBART **genera** párrafo nuevo | `false` | Experimento abstractivo (ES: suele degenerar → piso extractivo) |

Modelo library: `sshleifer/distilbart-cnn-12-6`. Override: `params.model_name`.
No se descarga en CI salvo `S5_ALLOW_MODEL_DOWNLOAD=1`.

---

## 2. Qué NO ES

| Cosa | Por qué no |
|------|------------|
| **RECOMP extractivo** (`recomp`) | Copia oraciones y reconstruye chunks. Otro motor, otro id. |
| **pruning / EXIT / CPC** | Familia `prune` + `keep_ratio`; no presupuesta `max_tokens` de resumen. |
| **LLMLingua-2** | Poda de *tokens* del prompt; no genera texto nuevo. |
| **RAPTOR** | Árbol offline en S3; no es paso S5 sobre el top-k. |

---

## 3. Extractivo vs abstractivo (teoría ↔ código)

| | Extractivo (`backend=offline`, C3) | Abstractivo (`backend=library`) |
|--|-------------------------------------|----------------------------------|
| Operación | Copia oraciones literales | Genera tokens nuevos (DistilBART) |
| Faithfulness trámites | Alta | Baja — puede fundir trámites / degenerar en ES |
| `s5_extractive` | `true` | `false` |
| `extras.mode` | `extractive_query_aware` | `abstractive` |
| `extras.hallucination_risk` | `false` | `true` |

**Decisión C3:** en ElMisio el id `summarization` de campaña es extractivo.
El abstractivo se midió, degeneró en español y no es el brazo declarado.

---

## 4. Flujo C-RS (rerank → summarization)

1. Rerank deja `top_n=5` chunks.
2. Summarizer **extractivo** condensa ≤ `max_tokens=256`.
3. Salida hacia S6.

YAML: `sequences/rerank_then_summarization.yaml`.

---

## 5. Contrato I/O

| Pieza | Valor |
|-------|--------|
| Puerto | `SummarizationEngine.apply(TechniqueInput) → TechniqueOutput` |
| `requires_query` | `true` |
| Params default | `max_tokens=256`, `backend=offline`, `scorer=tramite`, `prefer_facts=true` |
