# Checklist de verificación bibliográfica (C1)

Uso: antes de citar en el informe de ejecución, abrir la **URL canónica** y confirmar título/autores. No sustituye las fichas de 120 líneas.

El inventario completo de 221 ids está en [`catalogo.yaml`](catalogo.yaml). Abajo se detalla el **núcleo de 12** + evaluación del PDF. Para una cita nueva del catálogo: ritual de 30 segundos al final.

**Confianza**

| Nivel | Criterio |
|-------|----------|
| **Alto** | Peer-review en ACL/EMNLP/NAACL/ICLR/NeurIPS/SIGIR/TACL con URL de anthology, OpenReview o DOI de proceedings. |
| **Medio** | Preprint influyente, o demo track, o venue confirmado pero sin ficha local (mayor riesgo de error de *uso*, no de existencia). |

---

## Núcleo de reducción (12)

### 1. `jiang2023llmlingua` — LLMLingua

| Campo | Valor |
|-------|--------|
| URL canónica | https://aclanthology.org/2023.emnlp-main.825/ |
| PDF | https://aclanthology.org/2023.emnlp-main.825.pdf |
| DOI | https://doi.org/10.18653/v1/2023.emnlp-main.825 |
| Venue | EMNLP 2023 (Main), pp. 13358–13376 |
| Peer-review vs preprint | **Peer-reviewed** |
| Ficha local | **No** |
| Confianza | **Alto** (existencia). **Medio** en el PDF original: se usó para *Semantic Pruning* por coseno. |

Comprobar: título *LLMLingua: Compressing Prompts…*; no es LongLLMLingua ni LLMLingua-2.

### 2. `jiang2024longllmlingua` — LongLLMLingua

| Campo | Valor |
|-------|--------|
| URL canónica | https://aclanthology.org/2024.acl-long.91/ |
| PDF | https://aclanthology.org/2024.acl-long.91.pdf |
| DOI | https://doi.org/10.18653/v1/2024.acl-long.91 |
| arXiv | https://arxiv.org/abs/2310.06839 |
| Venue | ACL 2024 (Long Papers), pp. 1658–1677 |
| Peer-review vs preprint | **Peer-reviewed** (ACL); arXiv es preprint previo |
| Ficha | [`jiang2024longllmlingua.md`](../../Anteproyecto/documentacion/jiang2024longllmlingua.md) |
| Confianza | **Alto** |

Comprobar: prefijo **LongLLMLingua**; no es `jiang2024longrag`.

### 3. `pan2024llmlingua2` — LLMLingua-2

| Campo | Valor |
|-------|--------|
| URL canónica | https://aclanthology.org/2024.findings-acl.57/ |
| PDF | https://aclanthology.org/2024.findings-acl.57.pdf |
| DOI | https://doi.org/10.18653/v1/2024.findings-acl.57 |
| Venue | Findings of ACL 2024, pp. 963–981 |
| Peer-review vs preprint | **Peer-reviewed** (Findings ACL) |
| Ficha | [`pan2024llmlingua2.md`](../../Anteproyecto/documentacion/pan2024llmlingua2.md) |
| Confianza | **Alto** |

Comprobar: *Data Distillation… Task-Agnostic*; volumen **Findings**, no Long Papers.

### 4. `li2023selective` — Selective Context

| Campo | Valor |
|-------|--------|
| URL canónica | https://aclanthology.org/2023.emnlp-main.391/ |
| PDF | https://aclanthology.org/2023.emnlp-main.391.pdf |
| DOI | https://doi.org/10.18653/v1/2023.emnlp-main.391 |
| Venue | EMNLP 2023, pp. 6342–6353 |
| Peer-review vs preprint | **Peer-reviewed** |
| Ficha | [`li2023selective.md`](../../Anteproyecto/documentacion/li2023selective.md) |
| Confianza | **Alto** |

Comprobar: título *Compressing Context to Enhance Inference Efficiency…*; método **Selective Context**.

### 5. `xu2024recomp` — RECOMP

| Campo | Valor |
|-------|--------|
| URL canónica | https://openreview.net/forum?id=mlJLVigNHp |
| Proceedings | https://proceedings.iclr.cc/paper_files/paper/2024/hash/bda88ed2892f5e61c9a9bf215c566913-Abstract-Conference.html |
| arXiv | https://arxiv.org/abs/2310.04408 |
| Venue | ICLR 2024 |
| Peer-review vs preprint | **Peer-reviewed** (ICLR); arXiv:2310.04408 es preprint |
| Ficha local | **No** |
| Confianza | **Alto** |

Comprobar: Xu, Shi, Choi; *Compression and Selective Augmentation*; no confundir con `xu2024retrievalmeets`.

### 6. `lewis2020bart` — BART

| Campo | Valor |
|-------|--------|
| URL canónica | https://aclanthology.org/2020.acl-main.703/ |
| DOI | https://doi.org/10.18653/v1/2020.acl-main.703 |
| Venue | ACL 2020 |
| Peer-review vs preprint | **Peer-reviewed** |
| Ficha | [`lewis2020bart.md`](../../Anteproyecto/documentacion/lewis2020bart.md) |
| Confianza | **Alto** |

Comprobar: no es `lewis2020retrieval` (RAG, NeurIPS 2020).

### 7. `sarthi2024raptor` — RAPTOR

| Campo | Valor |
|-------|--------|
| URL canónica | https://openreview.net/forum?id=4wRj9kQjai |
| Venue | ICLR 2024 |
| Peer-review vs preprint | **Peer-reviewed** |
| Ficha | [`sarthi2024raptor.md`](../../Anteproyecto/documentacion/sarthi2024raptor.md) |
| Confianza | **Alto** |

Comprobar: *Recursive Abstractive Processing for Tree-Organized Retrieval*; Sarthi et al.

### 8. `cheng2024xrag` — xRAG

| Campo | Valor |
|-------|--------|
| URL canónica | https://openreview.net/forum?id=6pTlXqrO0p |
| Proceedings | https://proceedings.neurips.cc/paper_files/paper/2024/hash/c5cf13bfd3762821ef7607e63ee90075-Abstract.html |
| arXiv | https://arxiv.org/abs/2405.13792 |
| Venue | NeurIPS 2024 |
| Peer-review vs preprint | **Peer-reviewed** (NeurIPS); arXiv:2405.13792 es preprint |
| Ficha local | **No** |
| Confianza | **Alto** (existencia). **Medio** si se copia el uso del `main.tex` original (re-ranking). |

Comprobar: subtítulo *Extreme Context Compression… with One Token*; Cheng et al. **No** describe un cross-encoder.

### 9. `ge2024icae` — ICAE

| Campo | Valor |
|-------|--------|
| URL canónica | https://openreview.net/forum?id=uREj4ZuGJE |
| arXiv | https://arxiv.org/abs/2307.06945 |
| Venue | ICLR 2024 |
| Peer-review vs preprint | **Peer-reviewed** |
| Ficha | [`ge2024icae.md`](../../Anteproyecto/documentacion/ge2024icae.md) |
| Confianza | **Alto** |

Comprobar: *In-context Autoencoder*; no es xRAG.

### 10. `nogueira2019passage` — Passage Re-ranking with BERT

| Campo | Valor |
|-------|--------|
| URL canónica | https://arxiv.org/abs/1901.04085 |
| PDF | https://arxiv.org/pdf/1901.04085 |
| Venue | **Preprint** arXiv (cs.IR) |
| Peer-review vs preprint | **Preprint** (no etiquetar como EMNLP/SIGIR) |
| Ficha | [`nogueira2019passage.md`](../../Anteproyecto/documentacion/nogueira2019passage.md) |
| Confianza | **Medio** (existencia alta; peso epistémico de preprint) |

Comprobar: Nogueira & Cho, 2019; *Passage Re-ranking with BERT*.

### 11. `khattab2020colbert` — ColBERT

| Campo | Valor |
|-------|--------|
| URL canónica | https://dl.acm.org/doi/10.1145/3397271.3401075 |
| DOI | https://doi.org/10.1145/3397271.3401075 |
| arXiv | https://arxiv.org/abs/2004.12832 |
| Venue | SIGIR 2020, pp. 39–48 |
| Peer-review vs preprint | **Peer-reviewed** (ACM SIGIR) |
| Ficha | [`khattab2020colbert.md`](../../Anteproyecto/documentacion/khattab2020colbert.md) |
| Confianza | **Alto** |

Comprobar: *Contextualized Late Interaction over BERT*; no citarlo para explicar xRAG.

### 12. `jeong2024adaptive` — Adaptive-RAG

| Campo | Valor |
|-------|--------|
| URL canónica | https://aclanthology.org/2024.naacl-long.389/ |
| PDF | https://aclanthology.org/2024.naacl-long.389.pdf |
| DOI | https://doi.org/10.18653/v1/2024.naacl-long.389 |
| Venue | NAACL 2024 (Long Papers), pp. 7036–7050 |
| Peer-review vs preprint | **Peer-reviewed** |
| Ficha | [`jeong2024adaptive.md`](../../Anteproyecto/documentacion/jeong2024adaptive.md) |
| Confianza | **Alto** |

Comprobar: routing no-retrieval / RAG simple / iterativo.

---

## Re-ranking citado en el PDF (fuera de los 12, obligatorio para la corrección)

### `humeau2020poly` — Poly-encoders

| Campo | Valor |
|-------|--------|
| URL canónica | https://openreview.net/forum?id=HkfPSh05K7 |
| Venue | ICLR 2020 |
| Peer-review vs preprint | **Peer-reviewed** |
| Ficha local | **No** |
| Confianza | **Alto** (existencia). El error es de **etiqueta** en el PDF (sección XRAG). |

---

## Evaluación (S7) — fichas pedidas + RAGAS del PDF

### `es2024ragas` — RAGAS / RAGAs

| Campo | Valor |
|-------|--------|
| URL canónica | https://aclanthology.org/2024.eacl-demo.16/ |
| PDF | https://aclanthology.org/2024.eacl-demo.16.pdf |
| DOI | https://doi.org/10.18653/v1/2024.eacl-demo.16 |
| arXiv | https://arxiv.org/abs/2309.15217 |
| Venue | EACL 2024 **System Demonstrations**, pp. 150–158 |
| Peer-review vs preprint | **Peer-reviewed** (demo track, no Long Papers) |
| Ficha local | **No** |
| Confianza | **Alto** para citar el artefacto; **Medio** si se presenta como paper *main* de conferencia |

Comprobar: Es, James, Espinosa-Anke, Schockaert; métricas faithfulness / answer relevance / context relevance.

### `saadfalcon2024ares` — ARES

| Campo | Valor |
|-------|--------|
| URL canónica | https://aclanthology.org/2024.naacl-long.20/ |
| PDF | https://aclanthology.org/2024.naacl-long.20.pdf |
| DOI | https://doi.org/10.18653/v1/2024.naacl-long.20 |
| Venue | NAACL 2024 (Long Papers), pp. 338–354 |
| Peer-review vs preprint | **Peer-reviewed** |
| Ficha | [`saadfalcon2024ares.md`](../../Anteproyecto/documentacion/saadfalcon2024ares.md) |
| Confianza | **Alto** |

---

## Leídas para el mapa (no son el núcleo de 12; útiles en C3)

| Key | URL canónica | Estado | Ficha | Confianza |
|-----|--------------|--------|-------|-----------|
| `asai2024selfrag` | https://openreview.net/forum?id=hSyW5go0v8 | ICLR 2024, peer-reviewed | [sí](../../Anteproyecto/documentacion/asai2024selfrag.md) | Alto |
| `yan2024crag` | https://arxiv.org/abs/2401.15884 | **Preprint** | [sí](../../Anteproyecto/documentacion/yan2024crag.md) | Medio |
| `ru2024ragchecker` | https://arxiv.org/abs/2408.08067 | NeurIPS 2024 D&B (confirmar proceedings) | [sí](../../Anteproyecto/documentacion/ru2024ragchecker.md) | Alto tras OpenReview/proceedings |
| `zhang2020bertscore` | https://openreview.net/forum?id=SkeHuCVFDr | ICLR 2020, peer-reviewed | [sí](../../Anteproyecto/documentacion/zhang2020bertscore.md) | Alto |
| `xu2024retrievalmeets` | https://arxiv.org/abs/2310.03025 | ICLR 2024 (ficha: verificar OpenReview) | [sí](../../Anteproyecto/documentacion/xu2024retrievalmeets.md) | Alto tras OpenReview |
| `jiang2024longrag` | https://arxiv.org/abs/2406.15319 | **Preprint** (citado en PDF original) | **No** | Medio |
| `press2022alibi` | https://openreview.net/forum?id=R8sQPpGCv0 | ICLR 2022 | [sí](../../Anteproyecto/documentacion/press2022alibi.md) | Alto |

---

## Ritual de 30 segundos por cita nueva

1. Abrir la URL canónica (Anthology / OpenReview / ACM / DOI), no un blog.
2. Título y primer autor coinciden con la key.
3. Peer-review vs preprint queda explícito en el texto.
4. El paper cae en la etapa correcta (mapa): S3 índice, S4 retrieve/router, S5 compress/rerank, S7 eval.
5. Si es `cheng2024xrag`, no pegarlo al párrafo del cross-encoder.
