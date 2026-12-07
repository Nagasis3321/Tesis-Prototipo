# Estrés sostenido 15 min — ElMisio

- Generado: `2026-12-02T03:27:41.819903+00:00`
- Base: `https://tesis.ibstudio.tech/api`
- Duración pedida: 5.0 min | rate 6–12 q/min
- Completadas: **43/44** (err=0.0227) | efectivo **8.8 q/min**
- Kinds: `{'first_hot': 3, 'repeat_hot': 18, 'unique': 23}`

## Tiempos finales (compare wall)

- mean=50698.21 ms | p50=45434.0 | p95=81633.1 | max=109094.0
- elapsed total: 2642.45 s

## Cache S5 (misma pregunta, usuarios distintos)

- s5_from_cache rate: **0.3178** (41/129)
- heavy reduce first hot: {'n': 4, 'mean': 8225.5, 'p50': 5620.0}
- heavy reduce repeat hot: {'n': 36, 'mean': 8368.5, 'p50': 625.5}

## Tiempos por técnica (t_comp = reduce_ms)

- **truncate_chars**: t_comp p50=63.0 / p95=664.9499999999999 | retrieve p50=7900.5 | llm p50=3170.5 | answer_from_t0 p50=11845.5 (n=32)
- **pruning**: t_comp p50=25200.5 / p95=33606.1 | retrieve p50=8918.0 | llm p50=4274.0 | answer_from_t0 p50=37156.5 (n=22)
- **rerank_then_summarization**: t_comp p50=478.0 / p95=2282.6 | retrieve p50=7841.5 | llm p50=3089.0 | answer_from_t0 p50=11828.5 (n=22)
- **identity**: t_comp p50=105.0 / p95=2122.5 | retrieve p50=8659.5 | llm p50=5235.0 | answer_from_t0 p50=14916.0 (n=16)
- **rerank_then_llmlingua2**: t_comp p50=20188.0 / p95=36037.799999999996 | retrieve p50=10151.5 | llm p50=2820.0 | answer_from_t0 p50=35623.0 (n=18)
- **llmlingua2**: t_comp p50=12451.0 / p95=25268.899999999965 | retrieve p50=9094.0 | llm p50=2963.0 | answer_from_t0 p50=27676.0 (n=19)

## Hardware (host sampler)

- enabled=True ncpu=8
- cpu_norm p50=12.63625 p95=18.731999999999996 max=38.21125
- cpu_pct (docker) p95=149.85599999999997 max=305.69
- mem_pct p95=34.396 max=36.87
- samples=217

## Errores (sample)

- profile HTTP 409
