# Protocolo de capacidad pre-público (ejecutable)

## Precondiciones

1. `py -3 prototipo/deploy/scripts/vps_prepublic/sync_admin_from_vps.py`
2. Ventana **sin testers humanos** en el VPS
3. Clave SSH disponible si querés telemetría CPU/RAM (`docker stats`)
4. Confirmar costo LLM antes de peldaños ≥30

## Escalera

```powershell
py -3 prototipo/deploy/scripts/vps_prepublic/capacity_ladder.py `
  --api-only -y --max-concurrency 20 --steps 5,10,15,20
```

Peldaños canónicos: **5 → 10 → 15 → 20 → 30**.  
Tras un N_max estable, opcional: dual front en N_rec, y/o `--stream` para alinear a la UI.

## Métricas por peldaño

- `error_rate`, `turns_ok`, compare p50/p95/p99
- integridad PASS / losses
- health post (`db_ok`, `redis_ok`)
- CPU%/RAM% contenedor API + load host (si SSH)
- reinicios / OOM
- sample de errores (timeout / 429 / 5xx)

## Criterios

| Resultado | Condición |
|-----------|-----------|
| PASS peldaño | error ≤ umbral, p95 ≤ 90s, integridad OK, health OK, CPU no sostenida ≥90% >60s |
| STOP | viola lo anterior → `N_max` = último PASS |
| Falta hardware | `N_max` < objetivo público (default 15) tras stream/límites → upgrade o cupo |

## Informe

- `last_capacity_report.md` / `.json`
- **N recomendado público** = `floor(0.7 × N_max)`
- Publicar p50/p95 esperados y cupo de sesión

## Veredictos posibles

- `CAPACIDAD DESCONOCIDA` — sin peldaños corridos
- `SUFICIENTE para N≈…` — N_max ≥ objetivo
- `INSUFICIENTE sin upgrade / sin limitar compare` — N_max bajo objetivo
