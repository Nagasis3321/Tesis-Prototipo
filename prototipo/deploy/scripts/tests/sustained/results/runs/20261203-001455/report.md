# Estrés sostenido 15 min — ElMisio

- Generado: `2026-12-03T00:38:15.444297+00:00`
- Base: `https://tesis.ibstudio.tech/api`
- Duración pedida: 5.0 min | rate 6–12 q/min
- Completadas: **44/44** (err=0.0) | efectivo **8.8 q/min**
- Kinds: `{'first_hot': 3, 'repeat_hot': 18, 'unique': 23}`

## Tiempos finales (compare wall)

- mean=30750.02 ms | p50=26457.5 | p95=62681.350000000006 | max=77184.0
- elapsed total: 1019.97 s

## Cache S5 (misma pregunta, usuarios distintos)

- s5_from_cache rate: **0.447** (59/132)
- heavy reduce first hot: {'n': 6, 'mean': 8340.0, 'p50': 2462.0}
- heavy reduce repeat hot: {'n': 34, 'mean': 3056.62, 'p50': 337.5}

## Tiempos por técnica (t_comp = reduce_ms)

- **rerank_then_summarization**: t_comp p50=1873.0 / p95=8390.599999999999 | retrieve p50=8632.0 | llm p50=1415.0 | answer_from_t0 p50=13957.0 (n=23)
- **rerank_then_llmlingua2**: t_comp p50=1870.0 / p95=44620.0 | retrieve p50=5616.0 | llm p50=1422.0 | answer_from_t0 p50=17724.0 (n=21)
- **truncate_chars**: t_comp p50=156.0 / p95=7365.25 | retrieve p50=7776.0 | llm p50=1699.5 | answer_from_t0 p50=11072.5 (n=26)
- **pruning**: t_comp p50=3607.0 / p95=9708.5 | retrieve p50=4138.0 | llm p50=1250.0 | answer_from_t0 p50=11744.0 (n=23)
- **identity**: t_comp p50=140.5 / p95=7515.6 | retrieve p50=6814.5 | llm p50=1706.5 | answer_from_t0 p50=10415.5 (n=20)
- **llmlingua2**: t_comp p50=15826.0 / p95=46968.299999999974 | retrieve p50=7509.0 | llm p50=1256.0 | answer_from_t0 p50=17310.0 (n=19)

## Hardware (host sampler)

- enabled=True ncpu=8
- cpu_norm p50=12.32625 p95=12.53375 max=12.5775
- cpu_pct (docker) p95=100.27 max=100.62
- mem_pct p95=99.016 max=100.0
- samples=85
