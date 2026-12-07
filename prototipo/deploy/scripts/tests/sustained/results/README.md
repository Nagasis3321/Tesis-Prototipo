# Results — estrés sostenido

Comparaciones históricas del VPS **KVM8**.

## Layout

- `index.json` — últimas N corridas con métricas alineadas
- `COMPARE.md` — tabla + score `qpm / p50_s` (penaliza error)
- `runs/<run_id>/summary.json` — métricas comparables
- `runs/<run_id>/report.md` — informe humano
- `runs/<run_id>/full.json` — reporte crudo completo

Retención por defecto: **5** runs (rota al archivar uno nuevo).

## Regenerar índice

```powershell
py -3 prototipo/deploy/scripts/vps_prepublic/sustained_results.py rebuild
```
