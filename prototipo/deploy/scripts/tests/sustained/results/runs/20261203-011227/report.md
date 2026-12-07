# Estrés sostenido 15 min — ElMisio

- Generado: `2026-12-03T01:27:41.920535+00:00`
- Base: `https://tesis.ibstudio.tech/api`
- Duración pedida: 5.0 min | rate 6–12 q/min
- Completadas: **44/44** (err=0.0) | efectivo **8.8 q/min**
- Kinds: `{'first_hot': 3, 'repeat_hot': 18, 'unique': 23}`

## Tiempos finales (compare wall)

- mean=20437.93 ms | p50=14670.0 | p95=49019.85 | max=68172.0
- elapsed total: 563.84 s

## Cache S5 (misma pregunta, usuarios distintos)

- s5_from_cache rate: **0.7576** (100/132)
- heavy reduce first hot: {'n': 5, 'mean': 180.4, 'p50': 27.0}
- heavy reduce repeat hot: {'n': 41, 'mean': 286.51, 'p50': 168.0}

## Tiempos por técnica (t_comp = reduce_ms)

- **truncate_chars**: t_comp p50=133.5 / p95=770.8499999999998 | retrieve p50=4467.0 | llm p50=1506.5 | answer_from_t0 p50=6080.0 (n=22)
- **llmlingua2**: t_comp p50=153.0 / p95=33331.49999999998 | retrieve p50=5320.5 | llm p50=1256.0 | answer_from_t0 p50=9351.0 (n=38)
- **rerank_then_llmlingua2**: t_comp p50=503.0 / p95=41215.999999999985 | retrieve p50=5128.0 | llm p50=1274.0 | answer_from_t0 p50=9456.0 (n=17)
- **pruning**: t_comp p50=168.0 / p95=6847.999999999999 | retrieve p50=5319.0 | llm p50=1200.0 | answer_from_t0 p50=9837.0 (n=17)
- **rerank_then_summarization**: t_comp p50=462.0 / p95=5538.499999999998 | retrieve p50=5137.0 | llm p50=1112.0 | answer_from_t0 p50=8444.0 (n=27)
- **identity**: t_comp p50=146.0 / p95=3521.5 | retrieve p50=3357.0 | llm p50=1516.0 | answer_from_t0 p50=7448.0 (n=11)

## Hardware (host sampler)

- enabled=True ncpu=8
- cpu_norm p50=12.534375 p95=13.701437499999999 max=19.555
- cpu_pct (docker) p95=109.61149999999999 max=156.44
- mem_pct p95=66.7995 max=69.41
- samples=48
