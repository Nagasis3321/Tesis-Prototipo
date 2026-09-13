# NOTES — pruning (tesis TFC ElMisio)

Ancla proceso: Selective Context (`li2023selective`, EMNLP 2023) — borrado
extractivo de unidades hasta un ratio. Señal de score en ElMisio: **similitud
semántica con la consulta** (anteproyecto / `reimers2019sentence`).
Docs: `00-shared/tecnica-pruning.md`, `nucleo-reduccion.md` §4.

## Qué ES

Poda **extractiva a nivel oración**. Parte los chunks en `SentenceUnit`, puntúa
cada oración contra la query, borra las de menor score hasta cumplir
`keep_ratio` sobre **tokens aproximados**, y reconstruye el texto **en el
orden original**.

Las frases que quedan son **subcadenas del original**: no se parafrasea, no se
inventa un horario ni un arancel. Familia `prune`, unidad `sentence`,
`requires_query=true`. Default `keep_ratio=0.5`.

Analogía de trámite: un marcador que tacha encabezados y “el interesado
deberá…” y deja fechas, sedes y requisitos.

## Qué NO ES

- **No es LLMLingua-2** (`pan2024llmlingua2`): aquel comprime a **nivel token**
  con un encoder destilado (`id: llmlingua2`). Otro paper, otro motor.
- **No es resumen abstractivo** (RECOMP abstractivo / BART): no reescribe.
- **No es rerank** (`nogueira2019passage`): no reordena documentos ni elige
  “los mejores k chunks”. Recorta *dentro* de los chunks, por oración.
- **No es truncate**: truncate corta por el final del bloque, ciego a la query.
- **No es CPC** (`liskavets2024cpc`): CPC usa coseno BoW offline; pruning
  apunta a coseno denso MiniLM (o overlap como proxy).

## Paper-faithful vs proxy

| | Paper-faithful (default tesis) | Proxy offline |
|---|---|---|
| Señal | \(\mathrm{cos}(E(q), E(u))\) con MiniLM | `overlap_score` \|Q ∩ T\| / \|Q\| |
| Params | `scorer=semantic`, `backend=library` | `scorer=overlap` o `backend=offline` |
| `extras.scorer` | `semantic_cosine` | `overlap_lexical` |
| `extras.backend` | `library` | `offline` |
| Pesos | `sentence-transformers/all-MiniLM-L6-v2` (ElMisio S3/S4) | ninguno |
| Tests CI | mock `set_encode_override` o fallback | `scorer=overlap` (determinista) |

### vs Selective Context (Li 2023)

| | Paper (`li2023selective`) | Prototipo ElMisio (default) |
|---|---|---|
| Señal | Autoinformación \(I(u)=-\log P_{\mathrm{LM}}(u)\) | Coseno de embeddings query–oración |
| Query | Informatividad *intrínseca* (query-agnostic) | **Query-aware** (catálogo + anteproyecto) |
| Unidad | Unidades léxicas / frases | Oración (`SentenceUnit`) |
| Familia | Borrado extractivo hasta ratio | Igual: `keep_ratio` + orden original |

El anteproyecto **sí** define poda semántica como filtrado por similitud con
la consulta (SBERT / coseno). El default del motor sigue esa fórmula. Li 2023
sigue siendo ancla de *familia* (poda extractiva), no de la métrica exacta.

Si MiniLM no está instalado o `backend=offline` + `scorer=semantic`, el motor
cae a overlap y deja warning — misma forma split→score→ratio→rebuild.

## Riesgo ElMisio → faithfulness S7

En PDFs de trámites, una cláusula de **baja similitud** con la pregunta puede
ser normativa: “excepto menores”, “no corresponde…”, plazos, aranceles.
Borrarla acorta tokens y **rompe faithfulness** (RAGAS / Likert S7). Medir
ratio no alcanza: hay que mirar si la respuesta sigue anclada al PDF.

Mitigación de diseño: unidad **oración completa** (no dejar “el día 1” sin
el mes). `keep_ratio=0.7` (C-RPm) es más seguro que 0.5. Suele ir **después**
de un rerank (C-RP, C-RPT) para no gastar presupuesto en chunks irrelevantes.

## Jha 2024

Jha et al. (`jha2024characterizing`, ICML 2024 WS ES-FoMo): en LongBench el
**token pruning** a menudo pierde frente a métodos **extractivos de oración**.
El prototipo sigue esa preferencia: `UNIT_SENTENCE`, no spans de tokens.

## Prototipo

- **No muta la entrada:** clona chunks antes de puntuar/reconstruir.
- **Extras:** `sentences_in`, `sentences_out`, `keep_ratio`, `tokens_in`,
  `scorer`, `scorer_requested`, `model_name` (si library), sellos `family` /
  `unit` / `extractive` / `backend`.
- **Contrato:** `contract.py` + `offline/units.py`
  (`SentenceUnit`, `keep_sentences_by_ratio`, `rebuild_chunks`).
- **Motor / fachada / scorer:** `modules/pruning/engine.py`,
  `modules/pruning/semantic.py`, `techniques/pruning.py`.
- **Cómo llamar:**
  - Tesis / compare: `pruning` (defaults) o
    `{keep_ratio: 0.5, scorer: semantic, backend: library}`.
  - Suite sin pesos: `{scorer: overlap}` o `{backend: offline}`.
