# Tesis — ElMisio (TFC)

Trabajo final de carrera de **Isaac Lorenzo Terleski** y **Daniel Mauricio Velázquez** (Universidad Gastón Dachary): comparación de estrategias de reducción de tokens en chatbots con RAG (caso **ElMisio**).

**Prioridad del repo:** el prototipo experimental (`prototipo/`) — backend API + frontend Angular + técnicas S5 aisladas.

**Para agentes:** [`shared/AGENTS.md`](shared/AGENTS.md).

---

## Estructura

```
d:\Tesis\
  prototipo/                 # App de tesis (prioridad)
    http/                    # Backend FastAPI (/v1/*)
    web/                     # Frontend Angular (lab / testers)
    compression/             # Técnicas y secuencias YAML (S5)
    core/ generation/ …      # Pipeline S1–S7
    deploy/                  # Docker Compose (local + VPS)
    evaluation/              # Métricas / RAGAS / campaña
  ChatBot_ElMisio-GitLab/
    backend/                 # Producto ElMisio (KB + FAISS; no se modifica /answer/)
  ChatBot_ElMisio_Front-GitLab/
    frontend/                # Front React del producto (referencia)
  Bibliografia/              # Marco teórico y diagramas
  shared/                    # Memoria de proyecto (PML)
  Cambios/                   # Bitácora de desarrollo
  Anteproyecto__Terleski-Isaac__Velaquez-Mauricio.pdf
  main.tex
```

Producción: https://tesis.ibstudiosoluciones.cloud (`release` **1.2**).

---

## App de tesis (backend + frontend)

Contrato público:

| Endpoint | Rol |
|----------|-----|
| `POST /v1/chat` | S1–S4 (sin armar prompt) |
| `POST /v1/compare` / `…/stream` | Compare ciego A/B/C |
| `GET /v1/libraries` / `/v1/health` | Inventario y salud |
| Lab admin JWT | Participantes, stats, auditoría; vistas `/v1/lab/admin/views/*` (Redis→archivo) |

Técnicas: catálogo en `prototipo/compression/catalog/` + secuencias en `prototipo/compression/sequences/` + motores en `prototipo/compression/modules/`.

Guía: [`prototipo/README.md`](prototipo/README.md) · Docker: [`prototipo/deploy/README.md`](prototipo/deploy/README.md).

### Tests

```bash
py -3 -m pytest prototipo/tests -q --tb=short
```

Candado S1–S4 (FAISS real, sin Groq):

```bash
py -3 -m pytest prototipo/tests/test_elmisio_s1_s4.py -m elmisio_s4
```

### Docker (API + Angular + Postgres + Redis)

Desde `d:\Tesis`:

```bash
docker compose -f prototipo/deploy/docker-compose.yml up --build
```

- UI: http://localhost:4200  
- API: http://localhost:8000/v1/health  

VPS / lab: **solo Hostinger KVM8** (`189.24.33.28`) — normativo `shared/processes/lab-kvm8-obligatorio.md`. Update: `bash ~/Tesis-Prototipo/prototipo/deploy/scripts/vps_update.sh`.

---

## Producto ElMisio (referencia, no es el lab)

- Back: `ChatBot_ElMisio-GitLab/backend` — `POST /answer/` **no se modifica**.
- Front: `ChatBot_ElMisio_Front-GitLab/frontend` — React + Vite.
- El build Docker del prototipo **copia** `base_conocimiento_resumido/` + `App/faiss_index/` del backend.

Variables: solo nombres en `.env` locales (nunca versionar secretos). Plantilla: `prototipo/.env.example`.

---

## Prerrequisitos

| Herramienta | Nota |
|-------------|------|
| Python | 3.11+ |
| Node.js | 20+ (Angular del lab) |
| Docker | Stack completo del prototipo |
| Postgres 15 / Redis 7 | Via compose del lab |
