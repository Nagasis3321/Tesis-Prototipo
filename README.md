# Tesis — ElMisio (TFC)

Trabajo final de carrera de **Isaac Lorenzo Terleski** y **Daniel Mauricio Velázquez** (Universidad Gastón Dachary): comparación de estrategias de reducción de tokens en chatbots con RAG, usando el caso **ElMisio** (front React + back FastAPI).

**Para agentes:** leer primero [`shared/AGENTS.md`](shared/AGENTS.md) (Project Memory Layer). No reinterpretar el PDF del anteproyecto en cada sesión.

---

## Estructura del workspace

```
d:\Tesis\
  prototipo/                           # Núcleo modular S1–S7 (técnicas + bibliotecas)
  shared/                              # Memoria compartida (PML): anteproyecto, procesos, estado
  Cambios/                             # Log diario de desarrollo (append-only)
  ChatBot_ElMisio-GitLab/
    backend/                           # FastAPI + LangChain/Groq + Postgres
  ChatBot_ElMisio_Front-GitLab/
    frontend/                          # React + Vite + Redux Toolkit
  Anteproyecto__Terleski-Isaac__Velaquez-Mauricio.pdf
  main.tex
```

El prototipo experimental (`prototipo/`) es independiente del producto: `POST /answer/` no cambia. Guía: [`prototipo/README.md`](prototipo/README.md). Candado local S1–S4 (FAISS real, sin Groq): `py -3 -m pytest prototipo/tests/test_elmisio_s1_s4.py -m elmisio_s4`. Núcleo Identity: `py -3 -m pytest prototipo/tests -q -m "not elmisio_s4"`. Contrato testers (Angular ↔ API): `POST /v1/chat` (S1–S4, sin prompt) y `GET /v1/libraries`. Docker: [`prototipo/deploy/README.md`](prototipo/deploy/README.md) **después** de esa suite.

Los README dentro de `backend/` y `frontend/` están incompletos/desactualizados; **este archivo es la guía de colaboración**.

---

## Prerrequisitos

| Herramienta | Versión / nota |
|-------------|----------------|
| Python | **3.11+** (Dockerfile backend usa `python:3.11-slim`) |
| Node.js | **20+** (README front menciona 20.18; Dockerfile front usa Node 22 Alpine) |
| Postgres | **15** — ElMisio y lab del prototipo (`TESIS_DATABASE_URL`; Docker tesis en host 5433) |
| Redis | Cache caliente del prototipo (`TESIS_REDIS_URL`) |
| Docker | Opcional hoy; compose **no unificado** (ver abajo) |
| Git | Remotes actuales = GitLab Silicon Misiones; GitHub privado de tesis = objetivo futuro |

---

## Cómo levantar el BACK

Ruta: `ChatBot_ElMisio-GitLab/backend`

1. Crear y activar venv (el proyecto usa el nombre `Dependencies`):

```bash
python -m venv Dependencies
# Windows PowerShell:
.\Dependencies\Scripts\Activate.ps1
# Linux/macOS o Git Bash:
source Dependencies/bin/activate
```

2. Instalar dependencias:

```bash
pip install pip-tools
pip install -r Requirements.txt
```

3. Variables de entorno: crear `.env.dev` (también existen patrones `.env.stage` / `.env.prod`). **No hay `.env.example` versionado** al momento de escribir este README — pedí a tu compañero una plantilla sin secretos o copiá solo los *nombres* de la sección [Variables de entorno](#variables-de-entorno-nombres).

4. Arranque:

```bash
./start-dev.sh
```

El script pide entorno (`dev` / `stage` / `prod`), carga `.env.$ENV` y lanza:

```bash
python -m uvicorn main:app --host <CONECTION_BACK> --port <CONECTION_BACK_PORT>
```

Puerto habitual: **8000**.

> Nota: en Windows nativo, `start-dev.sh` requiere Git Bash/WSL. Alternativa: cargar las vars del `.env.dev` y ejecutar `uvicorn` a mano.

---

## Cómo levantar el FRONT

Ruta: `ChatBot_ElMisio_Front-GitLab/frontend`

```bash
npm i
npm run dev
```

Otros scripts útiles: `npm run stage`, `npm start` (mode prod), `npm run build:stage`, `npm run build:prod`.

El front habla con el back vía variables `VITE_BACKEND_*` (ver abajo).

---

## Variables de entorno (nombres)

**Solo nombres — nunca commits de valores/secretos.**

### Backend (`.env.dev` / `.env.stage` / `.env.prod`)

- `APP_ENV`, `DEBUG`, `LOG_LEVEL`, `PORT`
- `GROQ_API_KEY`
- `CONECTION_FRONT`, `CONECTION_FRONT_PORT`
- `CONECTION_BACK`, `CONECTION_BACK_PORT`
- `YOU_USE`
- `DB_USER`, `DB_PASSWORD`, `DB_HOST`, `DB_PORT`, `DB_NAME`
- `PRIVATE_KEY_PATH`, `PUBLIC_KEY_PATH`
- `JWT_ALGORITHM`, `JWT_EXP_DELTA_SECONDS`
- `SMTP_SERVER`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD`, `FROM_EMAIL`

`start-dev.sh` exige al menos: `GROQ_API_KEY`, `DB_USER`, `PRIVATE_KEY_PATH`, `CONECTION_FRONT`, `CONECTION_FRONT_PORT`, `CONECTION_BACK`, `CONECTION_BACK_PORT`, `YOU_USE`.

### Frontend (`.env` / modes Vite)

- `VITE_BACKEND_SERVER_URL`
- `VITE_BACKEND_LOCAL_URL`
- `VITE_BACKEND_LOCAL_PORT_URL`
- (código también referencia `VITE_ENV_USE`)

---

## Estado Docker (parcial)

Hoy hay **Dockerfiles y compose separados**, no un stack único front+back:

| Pieza | Ubicación | Notas |
|-------|-----------|--------|
| Backend compose | `backend/Docker-compose.yml` | Servicios `backend` + `db` (Postgres 15). Red **external** `elmisio_net`. Back en `172.25.0.10:8000`, DB `172.25.0.11:5432`. |
| Frontend compose | `frontend/Docker-compose.yml` | Solo servicio `frontend` → puerto 80. |
| Dockerfiles | uno en cada repo | Build multi-stage independientes. |

**Plan:** unificar en un compose de tesis (o monorepo) que levante red, Postgres, API y UI sin depender de redes externas ad hoc. Hasta entonces, desarrollo local con venv + `npm run dev` es el camino más simple.

Para el compose backend actual, crear la red antes si no existe:

```bash
docker network create elmisio_net
```

---

## Reglas Git / secretos

- Remotes actuales apuntan a **GitLab Silicon Misiones** (institucional). El **GitHub privado de la tesis** es objetivo futuro.
- **No** commitear `.env`, `.env.*`, keys JWT, API keys, ni credenciales SMTP/DB.
- **No** pushear secretos institucionales a GitHub (ni a forks públicos).
- Revisar `.gitignore` antes del primer push al remoto de tesis.
- Preferí compartir plantillas `.env.example` **sin valores**.

---

## Obligación: registrar cambios

Todo cambio de código, docs o infra se registra en append-only:

| Quién | Archivo |
|-------|---------|
| Isaac | [`Cambios/Isaac_Terleski.md`](Cambios/Isaac_Terleski.md) |
| Mauricio | [`Cambios/Mauricio_Velazquez.md`](Cambios/Mauricio_Velazquez.md) |

Formato: ver [`Cambios/README.md`](Cambios/README.md) y [`Cambios/_plantilla-entrada.md`](Cambios/_plantilla-entrada.md).

Proceso normativo para agentes y humanos: [`shared/processes/final-readme-cambios.md`](shared/processes/final-readme-cambios.md).

---

## Para agentes (checklist mínimo)

1. Leer [`shared/AGENTS.md`](shared/AGENTS.md).
2. Consultar `shared/index.yaml` y `shared/state/current.yaml`.
3. Trabajar; al cerrar, ejecutar el proceso **README + Cambios** (obligatorio si tocaste código/docs).
4. Preguntar autor (Isaac / Mauricio) si no está claro en qué log escribir.
