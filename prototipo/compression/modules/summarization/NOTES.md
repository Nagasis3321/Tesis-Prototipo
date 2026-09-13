# Summarization — condensación abstractiva query-aware (familia summarize)

Motor: `engine.py`. Fachada: `techniques/summarization.py` (`method_id=summarization`).
**No** es alias de `recomp`. RECOMP extractivo vive en `modules/recomp/` y
conserva su id intacto.

Anclas: `lewis2020bart` (ACL 2020, abstractivo encoder–decoder) y contraste
con `xu2024recomp` (ICLR 2024, rama extractiva). Docs de diseño:
`tecnica-summarization.md`, combinación C-RS (`04-C-RS_rerank-summarization`).

---

## 1. Qué ES

Resumen *para esa pregunta* sobre el top-k (o el top_n que dejó el rerank
en C-RS). Familia `summarize`.

| Backend | Qué hace | `s5_extractive` | Uso |
|---------|----------|-----------------|-----|
| **`library`** (default tesis) | Seq2seq (DistilBART / BART / mT5) **genera** un párrafo nuevo ≤ `max_tokens` | `false` | Experimento abstractivo |
| **`offline`** | Proxy **extractivo** determinista (copia oraciones útiles) | `true` | CI / sin pesos |

Modelo default: `sshleifer/distilbart-cnn-12-6` (liviano, familia BART).
Override: `params.model_name` (p. ej. `google/mt5-small` para español).
No se descarga en CI: `local_files_only=True` salvo `S5_ALLOW_MODEL_DOWNLOAD=1`.
Si no hay transformers o el modelo no está en caché → fallback offline con
warning `library_fallback=true`.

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

| | Extractivo (`recomp` / offline proxy) | Abstractivo (`backend=library`) |
|--|----------------------------------------|----------------------------------|
| Operación | Copia oraciones literales | Genera tokens nuevos (BART/mT5) |
| Faithfulness trámites | Alta | Baja — puede fundir “turno web” + “presencial” |
| `s5_extractive` | `true` | `false` |
| `extras.mode` | `extractive` / `offline_proxy_not_abstractive` | `abstractive` |
| `extras.hallucination_risk` | `false` | `true` |

**Riesgo de alucinación (fiel a la teoría):** el abstractivo puede inventar
un requisito o mezclar plazos entre PDFs. En ElMisio/trámites el extractivo
es más seguro; el id `summarization` existe para medir ese trade-off en C-RS,
C-ST, C-RST. El proxy offline **no** cuenta como abstractivo: el warning lo
dice en cada `apply`.

---

## 4. Flujo C-RS (rerank → summarization)

1. Rerank deja `top_n=5` chunks (texto intacto). *Ownership del CrossEncoder:
   otro agente; aquí solo se consume el id `rerank`.*
2. Summarizer abstractivo (o fallback offline) condensa ≤ `max_tokens=256`.
3. Salida hacia S6 (prompt + LLM).

YAML: `sequences/rerank_then_summarization.yaml`.

```text
run_compression_sequence("rerank_then_summarization", user_message=..., candidates=...)
```

---

## 5. Contrato I/O

| Pieza | Valor |
|-------|--------|
| Puerto | `SummarizationEngine.apply(TechniqueInput) → TechniqueOutput` |
| `requires_query` | `true` |
| Defaults | `{max_tokens: 256, backend: library}` |
| `s5_family` | `summarize` |
| `s5_unit` | `token` (library) / `sentence` (offline) |
| `s5_extractive` | `false` (library) / `true` (offline) |
| `s5_backend` | `library` \| `offline` |
| `s5_method` | `summarization` |

**Salida.** Un chunk `id=summary` con el condensado. No muta chunks de entrada.

**Extras clave:** `mode`, `max_tokens`, `model_name` (library),
`hallucination_risk`, `library_fallback`, `abstractive` (solo offline=false).
