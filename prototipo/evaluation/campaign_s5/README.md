# Campaña S5 — previsión de 6 políticas

Tres pasos. Este directorio es el corte experimental (no el catálogo de 16 YAML).

1. **Lógico** — `step1_descarte.yaml`: se tiran órdenes invertidos, sobrecompresión, hiperparámetros y técnicas que no ahorran tokens o no son texto para Groq.
2. **Implementación** — scorer `tramite` (params, default overlap intacto) + cadenas EXIT + runner.
3. **Test masivo** — 30 preguntas × políticas. Cada ítem deja la ficha `tesis.technique_eval.v1`.

**Significado de cada métrica (fuente canónica):** [`../METRICAS.md`](../METRICAS.md). Ahí está el concepto, la fórmula, la unidad y lo que **no** es cada campo (en particular el homónimo `tokens_out` campaña vs laboratorio). No redefinir columnas al redactar resultados.

Correr (retrieve léxico sobre PDFs de ElMisio; `--seed-only` usa chunks sintéticos cortos):

```bash
py -3 -m prototipo.evaluation.campaign_s5.run_campaign
```

Salida gitignored: `prototipo/evaluation/campaign_s5/results/campaign_latest.json`.
Resumen versionado: `results_summary.json`. Corte final: `freeze_six.yaml`.

En campaña `llm_ms` es estimado (`llm_ms_source: estimate`). En `POST /v1/compare` el tiempo de S6 es medido. Validez/hechos/dígitos solo existen en campaña (`must_keep`).
