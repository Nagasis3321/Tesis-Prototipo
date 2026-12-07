# Estrés sostenido 15 min — ElMisio

- Generado: `2026-12-02T23:35:43.274030+00:00`
- Base: `https://tesis.ibstudio.tech/api`
- Duración pedida: 5.0 min | rate 6–12 q/min
- Completadas: **2/44** (err=0.9545) | efectivo **8.8 q/min**
- Kinds: `{'first_hot': 3, 'repeat_hot': 18, 'unique': 23}`

## Tiempos finales (compare wall)

- mean=59307.0 ms | p50=59307.0 | p95=77552.7 | max=79580.0
- elapsed total: 715.28 s

## Cache S5 (misma pregunta, usuarios distintos)

- s5_from_cache rate: **0.3333** (2/6)
- heavy reduce first hot: {'n': 0, 'mean': None, 'p50': None}
- heavy reduce repeat hot: {'n': 0, 'mean': None, 'p50': None}

## Tiempos por técnica (t_comp = reduce_ms)

- **pruning**: t_comp p50=4376.0 / p95=5696.299999999999 | retrieve p50=6991.0 | llm p50=2074.0 | answer_from_t0 p50=14957.0 (n=2)
- **rerank_then_summarization**: t_comp p50=36.0 / p95=36.0 | retrieve p50=1747.0 | llm p50=942.0 | answer_from_t0 p50=2739.0 (n=1)
- **identity**: t_comp p50=35.0 / p95=35.0 | retrieve p50=1747.0 | llm p50=1290.0 | answer_from_t0 p50=3082.0 (n=1)
- **truncate_chars**: t_comp p50=6506.0 / p95=6506.0 | retrieve p50=12235.0 | llm p50=3071.0 | answer_from_t0 p50=23778.0 (n=1)
- **rerank_then_llmlingua2**: t_comp p50=32608.0 / p95=32608.0 | retrieve p50=12235.0 | llm p50=3000.0 | answer_from_t0 p50=50335.0 (n=1)

## Hardware (host sampler)

- enabled=True ncpu=8
- cpu_norm p50=10.390625 p95=12.450624999999999 max=12.4775
- cpu_pct (docker) p95=99.60499999999999 max=99.82
- mem_pct p95=100.0 max=100.0
- samples=60

## Errores (sample)

- compare HTTP 502 mode=None
- choice HTTP 502 arms=0
- identify/invite fail HTTP 502/502
- identify/invite fail HTTP 502/502
- identify/invite fail HTTP 502/502
- identify/invite fail HTTP 502/502
- identify/invite fail HTTP 502/502
- compare HTTP 502 mode=None
- compare HTTP 502 mode=None
- assign HTTP 502
- compare HTTP 502 mode=None
- assign HTTP 502
- assign HTTP 502
- identify/invite fail HTTP 502/502
- identify/invite fail HTTP 502/502
