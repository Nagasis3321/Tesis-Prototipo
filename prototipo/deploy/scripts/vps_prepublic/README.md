# Kit pre-público VPS — estrés (pico) + escalera de capacidad + integridad

Simula una oleada de testers reales contra **frontend (nginx/Angular) y API al mismo tiempo**, valida que **cada operación exitosa** quedó persistida/enlazada/exportable, y (con el perfil `ladder`) **encuentra el N máximo** de compare simultáneos que el VPS tolera bajo SLO.

No usa SSH ni `docker exec` en el loop HTTP (salvo telemetría host opcional y sync admin).

## Requisitos

- Python 3 en la laptop
- Credenciales **del VPS** (no las del `.env` local si difieren)
- API alcanzable (VPS o local)
- Clave SSH `~/.ssh/id_ed25519_isaac` para sync admin y (opcional) `docker stats`

URL canónica VPS:

```text
https://tesis.ibstudiosoluciones.cloud/api
https://tesis.ibstudiosoluciones.cloud
```

### Por qué fallaba con HTTP 401

El `prototipo/.env` local suele tener un `TESIS_ADMIN_PASSWORD` **distinto** al del servidor.
El kit ahora lee `vps_admin.env` (gitignored) y lo prioriza. Generarlo así:

```powershell
py -3 prototipo/deploy/scripts/vps_prepublic/sync_admin_from_vps.py
```

## Comandos canónicos

### Pico fijo (peak)

```powershell
py -3 prototipo/deploy/scripts/vps_prepublic/sync_admin_from_vps.py
py -3 prototipo/deploy/scripts/vps_prepublic/run_prepublic.py --base https://tesis.ibstudiosoluciones.cloud/api --profile peak -y
```

### Escalera de capacidad (recomendado antes de público)

Sube de a poco y **para** al primer peldaño que viola SLO (error, p95, integridad, health, CPU sostenida):

```powershell
py -3 prototipo/deploy/scripts/vps_prepublic/run_prepublic.py `
  --profile ladder --api-only -y --max-concurrency 20 --steps 5,10,15,20
```

O directo:

```powershell
py -3 prototipo/deploy/scripts/vps_prepublic/capacity_ladder.py --api-only -y --max-concurrency 20
```

Confirmá peldaños ≥30 (costo LLM) conscientemente. El informe queda en:

- `last_ladder_report.json`
- `last_capacity_report.json` / `last_capacity_report.md` → **N_max**, **N recomendado público** (= floor(0.7×N_max)), qué falló primero.

### Stream (alineado a la UI real)

```powershell
py -3 prototipo/deploy/scripts/vps_prepublic/run_prepublic.py --profile smoke --stream --api-only -y
```

## Perfiles

| Profile  | Concurrency | Por usuario | Umbral error API | Umbral front | Sleep durabilidad | p95 compare máx |
|----------|-------------|-------------|------------------|--------------|-------------------|-----------------|
| `smoke`  | 2           | 1           | 0%               | 5%           | 0 s               | 90 s            |
| `peak`   | 30          | 3           | 5%               | 5%           | 5 s               | 90 s            |
| `peak50` | 50          | 2           | 8%               | 8%           | 5 s               | 120 s           |
| `ladder` | 5→10→15→20→30 (STOP) | 1 | por peldaño (0% si ≤5; 5% si >5) | n/a (api-only default) | 3 s | 90 s |

Hard cap: `--concurrency` máximo **50**. Si es ≥ 40 y no pasás `-y`, pide confirmación `YES`.

Dry-run (solo health + login + baseline):

```bash
py -3 prototipo/deploy/scripts/vps_prepublic/run_prepublic.py --base … --dry-run -y
```

## Qué hace

1. **Preflight** — `GET /v1/health` (db_ok/redis_ok) + marca `degraded` si warmup reporta modelos auxiliares offline.
2. **Baseline** — `GET /v1/lab/data/tables`
3. **Stress** (pico) o **escalera** (varios picos con STOP)
   - **API:** N workers: identify → consent → profile(`scope=wave_id`) → assign → (compare → choice → likert) × per-user.
   - Compare: sync (`/v1/compare`) o `--stream` (`/v1/compare/stream`).
   - **Front (opcional):** index, bundles, SPA, health vía nginx.
   - **Host (ladder):** muestreo SSH de `docker stats` / load / restarts (si hay clave).
4. **Integridad** — deltas, huérfanos, answer/choice/likert/métricas S5, exports.
5. **Exclusión wave (ladder / `--exclude-wave`)** — marca participantes de estrés como `excluded` (no borra Postgres).
6. **Veredicto SLO** — error_rate + p95 compare + integridad + health (+ CPU en ladder).

## SLO tentativos (ajustables)

- `error_rate` ≤ umbral del perfil
- `compare_p95` ≤ 90 s (alerta UX >60 s; hard fail >120 s)
- integridad PASS
- `db_ok` / `redis_ok` post-oleada
- CPU contenedor API ≥90% sostenido >60 s → STOP (ladder)
- reinicio / OOM del contenedor → STOP

Flags: `--p95-max-ms`, `--p95-warn-ms`, `--p95-hard-ms`, `--error-rate-max`.

## Veredicto

- `PASS` — stress OK **y** SLO OK **y** integridad OK  
- `FAIL` — no abrir a público real; revisar `last_report.json` / `last_capacity_report.md`

## Costos y riesgos

- Cada compare = hasta **3** brazos LLM. Con `peak` (30×3) ≈ **90** compares → ~**270** generaciones.
- Escalera hasta N=20 (1 turno) ≈ ~50 compares ≈ ~150 generaciones (orden de magnitud).
- La corrida **puede degradar** el VPS (CPU, cola API, cuota Anthropic).
- **No** mezclar con testers humanos en vivo.
- No borra ni resetea Postgres. Los `wave.*` quedan marcados `excluded` si usás ladder/`--exclude-wave`.

## Relación con el orquestador V1

| Herramienta | Propósito |
|-------------|-----------|
| `orquestador_v1_campaign.py` | Gate funcional pequeño (5×5) + persistencia local vía Docker (`POST /v1/chat`) |
| **este kit** | Pico / escalera de capacidad remota + integridad vía API admin (`POST /v1/compare`) |

Correr primero un smoke/orquestador; después la escalera pre-público; recién ahí un peak si hace falta.

## Si FALLA

1. `GET /v1/health` — `db_ok` / `redis_ok` / `warmup.models_skip`
2. Logs del contenedor `api` en el VPS
3. Sección `integrity.losses` / `slo.reasons` del reporte
4. Reintentar con `--profile smoke` o `--steps 5,10` / `--max-concurrency 10`
5. Si preflight `degraded=true`, no mezclar el número de capacidad con una corrida “sana”
