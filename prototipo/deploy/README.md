# Stack Docker del prototipo de tesis

No es el chat de producción ElMisio (`POST /answer/` sigue aparte, en React).

Esto levanta:

1. **api** — FastAPI `prototipo.http.app`, contrato **`/v1/*`**.
2. **web** — Angular (chat estándar). Solo habla JSON con `/api/v1/*`.
3. **postgres** — fuente de verdad del laboratorio (testers, compare, cupos, `lab_audit_log`). Puerto host **5433**.
4. **redis** — cache caliente (stats, mapas ciegos, respuestas compare, S4, FAQ, refresh admin). No sustituye a Postgres. Flags: `TESIS_ANSWER_CACHE`, `TESIS_S4_CACHE`, `TESIS_FREQ_CACHE` (ver `.env.example`).

## Contrato (cajas negras)

| Quién | Qué conoce | Qué no conoce |
|-------|------------|---------------|
| Angular | `ChatRequest` / `ChatResponse` (`api.types.ts`) | Pipeline, FAISS, Groq, técnicas S5 |
| Backend | `IncomingUserPayload` → S1–S4 | Componentes Angular, DOM, RxJS |

- `POST /v1/chat` — mensaje + historial → S1 (texto), S2 (tokens), S3 (reusa índice), S4 (retrieve). **`prompt_built: false`** por defecto.
- `GET /v1/knowledge` — PDFs de `base_conocimiento_resumido` + FAISS **dentro** de la imagen.
- `GET /v1/runtime` — libs S1–S7 e inventario de la KB.
- `GET /v1/libraries` — bibliotecas de S1–S7 (S5 corre en el catálogo; S6 opt-in; S7 lab + RAGAS).
- `GET /v1/phases` — qué fase corre en el chat vs. solo libs.
- `GET /v1/health`

Admin lab (JWT): `GET /v1/lab/data`, `/data/tables` (conteos SQL), `/data/audit` (bitácora).

`generate: true` es opt-in (S6). El chatbot de testers no lo manda.

## Verificar ANTES de `docker compose up --build`

1. Secretos / GitHub: `py -3 prototipo/deploy/scripts/preflight_github.py` (debe ser OK).
2. `cp prototipo/.env.example prototipo/.env` y completar claves (nunca versionar `.env`).
3. `py -3 -m pytest prototipo/tests -q --tb=short`
4. Revisar que `test_http_app.py` (si hay FastAPI) deje `prompt_built == false`.
5. Inventario: `GET /v1/libraries` o el test `test_libraries_inventory.py`.

Contexto de build = **raíz del repo** (`d:\Tesis`): hace falta `ChatBot_ElMisio-GitLab/backend` con `base_conocimiento_resumido/` (9 PDFs) + `App/faiss_index/`. El `.dockerignore` excluye `.env` y `App/keys`.

VPS: usá también `docker-compose.vps.yml` (ver `VPS-V1.md`).

### Observability (Alloy → Loki)

Overlay opcional: logs de **todos** los contenedores del proyecto hacia Loki; Admin consulta vía JWT (`/v1/lab/ops-logs` + `summary`, export `ops-logs-*.csv`). Grafana solo en `127.0.0.1:3000` (túnel SSH).

```bash
# Flag en VPS / .vps_profile: export TESIS_COMPOSE_OBS=1  (vps_update.sh lo incluye)
docker compose -f prototipo/deploy/docker-compose.yml \
  -f prototipo/deploy/docker-compose.vps.yml \
  -f prototipo/deploy/docker-compose.observability.yml up -d
```

Labels Loki de baja cardinalidad: `compose_project=elmisio-tesis`, `compose_service`, `role`, `family` (`s4|pruning|llmlingua|summarization|none`), `level`. `corr_id`/`job_id` van a structured metadata + JSON (`duration_ms`, `phase`, …).

Admin: **Salud** (`/administracion/salud`) — CPU/RAM host + contenedores vs presupuesto (docker.sock RO, `TESIS_HOST_METRICS=1`). Trazas: timeline por `corr_id`, live tail, incidente.md, bitacora-pack.zip.

Dashboards provisionados: **Tesis · Overview** (`tesis-overview`) y **Tesis · Explore / corr_id** (`tesis-explore`). Acceso:

```bash
ssh -L 3000:127.0.0.1:3000 isaac@189.24.33.28
# browser → http://127.0.0.1:3000  (admin / TESIS_GRAFANA_PASSWORD)
```

Presupuesto KVM8 aprox.: Alloy 256 MiB · Loki 768 MiB · Grafana 256 MiB. Retención Loki 7 días. `TESIS_LOKI_URL=http://loki:3100` en `.env`.

## Levantar

Desde `d:\Tesis` (hace falta Docker Desktop). El primer build baja torch y el resto de S1–S7 (varios minutos):

```bash
docker compose -f prototipo/deploy/docker-compose.yml up --build
```

- UI: http://localhost:4200
- API: http://localhost:8000/v1/health  y  http://localhost:8000/docs
- Libs: http://localhost:8000/v1/runtime  (todas `ok` si la imagen está completa)

La imagen API **copia** `base_conocimiento_resumido/` (9 PDFs de trámites) y `App/faiss_index/`. No hay volume del host: el contenedor es autosuficiente. El build falla si faltan esos documentos (`python -m prototipo.http.knowledge`).

La imagen también instala `Requirements.txt` de ElMisio **más** [`requirements-s-phases.txt`](requirements-s-phases.txt). No descarga pesos de SmolLM2 en el build.

Opcional, S6 con Claude (laboratorio del prototipo):

```bash
# prototipo/.env (no se versiona)
ANTHROPIC_API_KEY=...
```

Opcional, S6 con Groq en ElMisio (no es el camino del prototipo):

```bash
# PowerShell
$env:GROQ_API_KEY="..."
```

Sin clave, compare/chat usan Echo. Con `prototipo/.env` y `ANTHROPIC_API_KEY`, compare manda pregunta + historial + contexto S5 a Claude. Los tests no llaman a la API.

## Qué no entra

- Frontend React de ElMisio
- Postgres / JWT / cupo diario **de ElMisio** (el lab de tesis sí usa Postgres propio)
- Pesos opcionales de papers (LLMLingua GPU, CrossEncoder, SmolLM2): no se bajan en el build; el catálogo S5 usa motores extractivos offline.
