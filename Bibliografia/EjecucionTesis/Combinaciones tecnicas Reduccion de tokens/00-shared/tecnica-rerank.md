# Técnica: re-ranking (elegir cuáles fragmentos)

Se usa en: C-RT, C-RL, C-RP, C-RS, C-R3T, C-RPT, C-RLT, C-RST, C-RPm, C-RL250, C-R3LT.

## Al nivel más simple

Imagina que el buscador ya trajo 7 fotocopias (páginas de PDFs distintos). La pregunta es “¿cuándo inscribo el DNI?”. Algunas fotocopias hablan de DNI, otras de un impuesto municipal.

El **re-ranker** no recorta el texto de cada fotocopia. Es un segundo lector que pone una nota (0 a 1) de “qué tan bien responde *esta* pregunta *este* fragmento” y se queda con las `top_n` mejores. Las otras se tiran enteras.

Si `top_n` es igual a las 7 que ya venían, **no ahorrás tokens**. Solo cambia el orden. Por eso casi nunca se usa sola: después hace falta truncate, pruning, LLMLingua-2 o un resumen.

## Qué entra y qué sale

- Entra: lista de chunks + la pregunta.
- Sale: la misma lista, más corta y reordenada. El texto de cada chunk que sobrevivió está **intacto**.
- `requires_query`: sí. Sin pregunta no hay “relevancia”.

Analogía: ordenar carpetas en un escritorio y tirar las que no son del trámite. No se tachan renglones dentro de la carpeta.

## Cómo lo hace (lógica)

Un **cross-encoder** (BERT de rerank, tipo Nogueira 2019) lee *juntos* pregunta y chunk, y da un score. Es más lento y más preciso que el FAISS/BM25 de S4, que miró pregunta y documento por separado.

ColBERT (late interaction) es la variante más liviana: compara token a token sin unir todo en un solo vector. Misma idea de “reordenar”, otro motor. En el prototipo el id es uno: `rerank`. El motor se enchufa en el adapter, no en cada YAML.

## Resultados que da

| Qué mejora | Qué no hace |
|------------|-------------|
| Sube el PDF correcto (RENAPER vs municipio) | No acorta un PDF largo |
| Baja ruido *lost-in-the-middle* si el bueno queda primero | Si S4 no trajo el párrafo, no lo inventa |
| Ahorra tokens **solo** si `top_n` < k | Un `top_n=7` sobre 7 chunks = 0 ahorro |

Escenario 6×800 tok, `top_n=5`: ~4 000 tokens (ratio ~1,2×). `top_n=3`: ~2 400.

Riesgo ElMisio: una pregunta que necesita **dos** organismos (DNI + turno municipal). `top_n=3` puede tirar el segundo PDF.

## Costo

- **`backend=offline` (CI / fallback)**: overlap léxico o `scorer=bow`. Sin pesos, sin Docker, latencia despreciable sobre 5–7 chunks. No es el paper.
- **`backend=library` (camino paper-faithful)**: `sentence_transformers.CrossEncoder` (default `cross-encoder/mmarco-mMiniLMv2-L12-H384-v1`, multilingual). ~80–150 ms sobre 5–7 textos. Si faltan deps o pesos en caché → cae a offline con warning (no rompe CI). Env `RERANK_ALLOW_DOWNLOAD=1` permite bajar el modelo. Override de modelo: param `model` o env `RERANK_CROSS_ENCODER_MODEL`.
- El decorator de producto ya existe (`RerankingRetriever`); S5 no re-busca en FAISS.

## En el prototipo

Id: `rerank`. Params: `top_n` (default 7), `backend` (`offline` \| `library`), `scorer` (solo offline), `model` (HF id del CrossEncoder). Motor: `modules/rerank/engine.py` + `library.py`. Metadata: `rerank_score`. **Para tesis/compare el camino fiel es CrossEncoder (`backend=library`)**. Offline es el proxy léxico de CI. ColBERT MaxSim no está cableado. En pipeline grande el patrón equivalente es `RerankingRetriever(..., top_n=7)`.
