# NOTES — pruning (tesis TFC ElMisio)

Ancla: `li2023selective` Selective Context (Li, Dong, Guerin, Lin; EMNLP 2023).
Docs: `00-shared/tecnica-pruning.md`, `nucleo-reduccion.md` §4.

## Qué ES

Poda **extractiva a nivel oración**. Parte los chunks en `SentenceUnit`, puntúa
cada oración, borra las de menor score hasta cumplir `keep_ratio` sobre
**tokens aproximados**, y reconstruye el texto **en el orden original**.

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

## GAP vs Li 2023 (Selective Context)

| | Paper (`li2023selective`) | Prototipo ElMisio |
|---|---|---|
| Señal | Autoinformación \(I(u)=-\log P_{\mathrm{LM}}(u)\) de un LM auxiliar | Overlap léxico query ∩ oración (`overlap_score`) |
| Query | Informatividad *intrínseca* (query-agnostic en el núcleo) | **Query-aware** (catálogo ElMisio) |
| Unidad | Unidades léxicas / frases (SpaCy en el repo) | Oración (`split_sentences` + `SentenceUnit`) |
| Backend | LM chico (p. ej. GPT-2) | Offline, sin Docker, sin pesos |

El paper **no** es “poda por coseno con la query (SBERT)”. El prototipo tampoco
usa embeddings: es intersección de tokens, barata y auditable.

**Por qué el GAP.** Restricciones del TFC: S5 no llama a Groq, no baja
transformers, no corre Selective Context en Docker. El overlap query-aware
conserva la *familia* (borrado extractivo hasta un ratio) y la *unidad* que
Jha recomienda para trámites. C3 puede citar el paper como ancla y declarar
el scorer como aproximación.

## Riesgo ElMisio → faithfulness S7

En PDFs de trámites, una cláusula de **baja overlap** con la pregunta puede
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

## Prototipo (mejoras)

- **No muta la entrada:** clona chunks antes de puntuar/reconstruir;
  `rebuild_chunks` / `stamped` también clonan.
- **Extras:** `sentences_in`, `sentences_out`, `keep_ratio`, `tokens_in`,
  `scorer=overlap_lexical` (constante `SCORER_ID`).
- **Contrato:** `contract.py` + `offline/units.py`
  (`SentenceUnit`, `keep_sentences_by_ratio`, `rebuild_chunks`).
- **Motor / fachada:** `modules/pruning/engine.py`, `techniques/pruning.py`.
