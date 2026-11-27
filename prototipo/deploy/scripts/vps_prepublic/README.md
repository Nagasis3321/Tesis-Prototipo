# Kit pre-público VPS — estrés (pico) + integridad de datos

Simula una oleada de testers reales contra **frontend (nginx/Angular) y API al mismo tiempo**, y valida que **cada operación exitosa** quedó persistida, enlazada y exportable (sin pérdida de valor de investigación).

No usa SSH ni `docker exec`: HTTP al origen web + `/api/v1/*` con JWT admin.

## Requisitos

- Python 3 en la laptop
- Credenciales **del VPS** (no las del `.env` local si difieren)
- API alcanzable (VPS o local)
- Clave SSH `~/.ssh/id_ed25519_isaac` para sync automático de admin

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

## Comando canónico (pico, PowerShell)

```powershell
py -3 prototipo/deploy/scripts/vps_prepublic/sync_admin_from_vps.py
py -3 prototipo/deploy/scripts/vps_prepublic/run_prepublic.py --base https://tesis.ibstudiosoluciones.cloud/api --concurrency 30 --per-user 3 --profile peak -y
```

Perfiles:

| Profile  | Concurrency | Por usuario | Umbral error rate | Sleep durabilidad |
|----------|-------------|-------------|-------------------|-------------------|
| `smoke`  | 2           | 1           | 0%                | 0 s               |
| `peak`   | 30          | 3           | 5%                | 5 s               |
| `peak50` | 50          | 2           | 8%                | 5 s               |

Hard cap: `--concurrency` máximo **50**. Si es ≥ 40 y no pasás `-y`, pide confirmación `YES`.

Dry-run (solo health + login + baseline):

```bash
py -3 prototipo/deploy/scripts/vps_prepublic/run_prepublic.py --base … --dry-run -y
```

Smoke local:

```bash
py -3 prototipo/deploy/scripts/vps_prepublic/run_prepublic.py \
  --base http://localhost:8000 --profile smoke -y
```

## Qué hace

1. **Baseline** — `GET /v1/lab/data/tables`
2. **Stress dual (en paralelo)**  
   - **API:** N workers: invite → consent → profile → assign → (`compare` → `choice` → `likert`) × per-user (gold + `wave_id`).  
   - **Front:** N workers: `index.html`, bundles JS/CSS, rutas SPA (`/participante/*`, login admin) y `GET /api/v1/health` vía nginx.  
   Flags: `--web https://…` (default deriva de `--base`), `--front-rounds 2`, `--api-only` para desactivar el front.
3. **Integridad** — relee tables + `export/dataset.json` + CSVs admin y chequea:
   - deltas de conteos ≥ ops OK (nunca negativos)
   - sin traces/feedback huérfanos
   - IDs únicos
   - cada turn OK del stress tiene traces con answer, choice enlazada, likert y métricas S5 no nulas
   - exports parseables
   - participantes de la oleada visibles en el dataset
   - (opcional) conteos estables tras un sleep corto

## Veredicto

- `PASS` — error rate API ≤ umbral **y** error rate front ≤ umbral **y** integridad OK  
- `FAIL` — no abrir a público real; revisar `last_report.json`

Reporte: `prototipo/deploy/scripts/vps_prepublic/last_report.json` (gitignored).

Scripts sueltos:

```bash
py -3 prototipo/deploy/scripts/vps_prepublic/stress_wave.py --concurrency 30 --per-user 3 -y
py -3 prototipo/deploy/scripts/vps_prepublic/data_integrity.py --stress-report …/last_stress_report.json
```

## Costos y riesgos

- Cada compare = hasta **3** brazos LLM. Con `peak` (30×3) ≈ **90** compares → ~**270** generaciones.
- La corrida **puede degradar** el VPS (CPU, cola API, cuota Anthropic/Groq).
- **No** mezclar con testers humanos en vivo.
- No borra ni resetea Postgres.

## Relación con el orquestador V1

| Herramienta | Propósito |
|-------------|-----------|
| `orquestador_v1_campaign.py` | Gate funcional pequeño (p.ej. 5×5) + persistencia local vía Docker |
| **este kit** | Pico concurrente remoto + integridad/enlaces vía API admin |

Correr primero un smoke/orquestador; después el pico pre-público.

## Si FALLA

1. `GET /v1/health` — `db_ok` / `redis_ok`
2. Logs del contenedor `api` en el VPS
3. Sección `integrity.losses` del reporte (ops HTTP OK sin fila/enlace en export)
4. Reintentar con `--profile smoke` o `--concurrency 5` para aislar
