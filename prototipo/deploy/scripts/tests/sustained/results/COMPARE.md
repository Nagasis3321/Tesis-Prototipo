# Comparación — estrés sostenido (KVM8)

Últimas **5** corridas (más reciente primero). Schema `tesis.prepublic.sustained_summary.v1`. Retención: 5.
Horarios en **ART (UTC-3)**. Índice regenerado: `2026-12-02 22:27`.

| fecha/hora (ART) | run_id | label | min | rate | qpm | ok/tot | err | p50 | p95 | max | S5 cache | mem p95 |
|------------------|--------|-------|-----|------|-----|--------|-----|-----|-----|-----|----------|---------|
| **2026-12-02 22:27** | `20261203-011227` | actual | 5 | 6–12 | 8.8 | 44/44 | 0.0% | 14.7s | 49.0s | 68.2s | 75.8% | 66.8 |
| **2026-12-02 21:38** | `20261203-001455` | latest | 5 | 6–12 | 8.8 | 44/44 | 0.0% | 26.5s | 62.7s | 77.2s | 44.7% | 99.0 |
| **2026-12-02 20:35** | `20261202-232206` | latest | 5 | 6–12 | 8.8 | 2/44 | 95.5% | 59.3s | 77.6s | 79.6s | 33.3% | 100.0 |
| **2026-12-02 20:21** | `20261202-231349` | latest | 5 | 6–12 | 8.8 | 1/44 | 97.7% | 25.7s | 25.7s | 25.7s | 33.3% | 99.5 |
| **2026-12-02 00:27** | `20261202-024228` | latest | 5 | 6–12 | 8.8 | 43/44 | 2.3% | 45.4s | 81.6s | 109.1s | 31.8% | 34.4 |

## Cómo leer

- **fecha/hora**: `generated_at` del reporte, en ART.
- **actual**: primera fila = último run (`last_sustained_15m.*`).
- **rate / qpm**: estrés pedido vs efectivo (consultas/min en la ventana).
- **p50/p95/max**: wall de compare (ms→s en la tabla).
- **S5 cache**: hit rate cross-user misma pregunta.
- Detalle por run: `runs/<run_id>/summary.json` + `report.md`.

## Score simple (qpm / p50_s), mayor = mejor throughput relativo

- `2026-12-02 22:27` `20261203-011227`: **0.600**
- `2026-12-02 21:38` `20261203-001455`: **0.333**
- `2026-12-02 00:27` `20261202-024228`: **0.189**
- `2026-12-02 20:21` `20261202-231349`: **0.008**
- `2026-12-02 20:35` `20261202-232206`: **0.007**
