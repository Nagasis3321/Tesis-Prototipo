# Estrés sostenido 15 min — ElMisio

- Generado: `2026-12-02T23:21:01.675640+00:00`
- Base: `https://tesis.ibstudio.tech/api`
- Duración pedida: 5.0 min | rate 6–12 q/min
- Completadas: **1/44** (err=0.9773) | efectivo **8.8 q/min**
- Kinds: `{'first_hot': 3, 'repeat_hot': 18, 'unique': 23}`

## Tiempos finales (compare wall)

- mean=25727.0 ms | p50=25727.0 | p95=25727.0 | max=25727.0
- elapsed total: 411.69 s

## Cache S5 (misma pregunta, usuarios distintos)

- s5_from_cache rate: **0.3333** (1/3)
- heavy reduce first hot: {'n': 0, 'mean': None, 'p50': None}
- heavy reduce repeat hot: {'n': 0, 'mean': None, 'p50': None}

## Tiempos por técnica (t_comp = reduce_ms)

- **rerank_then_llmlingua2**: t_comp p50=23452.0 / p95=23452.0 | retrieve p50=12.0 | llm p50=1674.0 | answer_from_t0 p50=25546.0 (n=1)
- **pruning**: t_comp p50=25.0 / p95=25.0 | retrieve p50=12.0 | llm p50=1631.0 | answer_from_t0 p50=2051.0 (n=1)
- **truncate_chars**: t_comp p50=402.0 / p95=402.0 | retrieve p50=12.0 | llm p50=2095.0 | answer_from_t0 p50=2524.0 (n=1)

## Hardware (host sampler)

- enabled=True ncpu=8
- cpu_norm p50=11.91125 p95=12.552 max=12.62625
- cpu_pct (docker) p95=100.416 max=101.01
- mem_pct p95=99.51599999999999 max=100.0
- samples=35

## Errores (sample)

- profile HTTP 502
- profile HTTP 502
- profile HTTP 502
- profile HTTP 502
- profile HTTP 502
- consent HTTP 502
- identify/invite fail HTTP 0/502
- identify/invite fail HTTP 0/502
- identify/invite fail HTTP 0/502
- identify/invite fail HTTP 502/502
- identify/invite fail HTTP 502/502
- identify/invite fail HTTP 502/502
- identify/invite fail HTTP 502/502
- identify/invite fail HTTP 502/502
- identify/invite fail HTTP 502/502
