# Informe de estado — ChatBot ElMisio (tesis)

## 1. Resumen ejecutivo

El código en `d:\Tesis` es el **sistema ElMisio de Silicon Misiones** (front y back separados), no un prototipo mínimo de tesis. Backend: **FastAPI + LangChain + Groq (llama-3.3-70b-versatile) + FAISS + BM25 + Postgres**. Frontend: **React 19 + Vite + Redux Toolkit Query + Bootstrap**. Chat autenticado por **JWT RS256** vía `POST /answer/` → `process_chain` (RAG híbrido, historial, límites diarios de tokens, suspensión por mensajes indebidos). Hay admin/FAQs/métricas/reportes/emails; Telegram solo como notificación auxiliar (vars no están en `.env.dev`). **No hay WebSocket de chat** (solo HTTP). Docker existe **por pieza** (front y back separados); **no hay compose unificado** → semáforo **rojo** para “sistema completo compartible”. Remotes: **GitLab institucional**. En disco hay **secrets reales** (GROQ, SMTP, DB) en `.env.dev`; front `.env` **no está en `.gitignore`**. Para tesis: útil como **caso/base RAG**, pero el alcance del anteproyecto pide un **prototipo experimental modular**, no este producto completo.

---

## 2. Arquitectura y componentes

### Layout en disco

| Pieza | Ruta | Repo Git |
|--------|------|----------|
| Backend | `d:\Tesis\ChatBot_ElMisio-GitLab\backend` | `.git` propio → GitLab `.../elmisio/backend.git` |
| Contenedor back | `d:\Tesis\ChatBot_ElMisio-GitLab` | También tiene `.git` (sin remote útil) → **repo anidado** |
| Frontend | `d:\Tesis\ChatBot_ElMisio_Front-GitLab\frontend` | `.git` → GitLab `.../elmisio/frontend.git` |
| Tesis LaTeX | `d:\Tesis\main.tex` | Sin `.git` en `d:\Tesis` |

### Backend (Python)

- Entrada: `main.py` (FastAPI, Swagger en `/mi-swagger`, CORS, crea tablas/roles al arrancar).
- Routers montados: `chatbot`, `user_auth`, `knowledge_base`, `chat_history`, `metrics`, `faqs`, `reports`, `user_management`.
- Existen `App/routers/auth.py` (JWT helper) y `email.py` (casi vacío; emails van por servicios).
- RAG: `App/services/rag_engine_chat.py` → embeddings HF `sentence-transformers/all-MiniLM-L6-v2`, FAISS por categoría + global (`App/faiss_index/`), BM25, soft routing (`retrieval.py`), aliases (`data/aliases.json`).
- KB: `base_conocimiento_original/` y `base_conocimiento_resumido/` (9 docs cada uno; categorías: ATM, boleto, EMSA, Madariaga, Municipalidad, Policía, RENAPER, vacunación, info chatbot).
- DB SQLAlchemy: roles `admin`/`user`, users, conversations, messages (tokens/latencia), faqs, suspensions, OTP.
- Extra: SMTP (`email_service.py`), Telegram notify (`Telegram_service.py`), clasificador indebidos (`App/models/clasificador.pkl` **trackeado**), reportes PDF, Google login/register.

### Frontend (JS)

- Páginas: login, dashboard, chat, FAQs, historial, organismos, reportes (`src/router/Router.jsx`).
- API: RTK Query (`ApiSlice.jsx` + `customBaseQuery.jsx` + petitions).
- Auth: Bearer JWT (`AuthService.jsx`, guards `AuthGate` / `PrivateRoute`).
- Dev server Vite: host `0.0.0.0`, puerto **5173**.

### Flujo de chat (resumido)

1. Login → JWT (RS256, keys en `App/keys/*.pem`).
2. Front `useChatMutation` → `POST /answer/` con Bearer.
3. `process_chain`: check mensaje indebido / suspensión → límite **20 000 tokens/día** → historial → retrieval BM25+FAISS → LLM Groq → guarda mensaje/métricas.

---

## 3. Cómo se levanta hoy

### Backend (manual)

Documentado en `backend/README.md` (parcialmente **desactualizado**: menciona `./start.sh`, **no existe**).

Real:

1. `python -m venv Dependencies` → activar → `pip install -r Requirements.txt` (también `requirements.in` / pip-tools).
2. Crear `.env.dev` / `.env.stage` / `.env.prod` + keys PEM en `App/keys/`.
3. Postgres local con vars `DB_*` (en `.env.dev` local: DB `db_chatbot`, user `postgres`).
4. Ejecutar `./start-dev.sh` (menú stage/prod/dev) → carga `.env.$ENV` → `uvicorn main:app` en `CONECTION_BACK`:`CONECTION_BACK_PORT` (típicamente **8000**).
5. CI/prod scripts: `start-stage-ci.sh`, `start-prod-ci.sh` (stage: `uvicorn` en `0.0.0.0` sin puerto explícito en el script).

**Bug observado en `start-dev.sh`:** activa venv si `$ENTORNO == "dev"`, pero la variable seteada es `$ENV` → el venv puede no activarse.

Vars críticas que exige el script: `GROQ_API_KEY`, `DB_USER`, `PRIVATE_KEY_PATH`, `CONECTION_FRONT`, `CONECTION_FRONT_PORT`, `CONECTION_BACK`, `CONECTION_BACK_PORT`, `YOU_USE`.

### Frontend (manual)

1. Node (README menciona 20.18; Dockerfile usa **22.18**).
2. `npm i` en `frontend/`.
3. Archivo `.env` con:
   - `VITE_BACKEND_LOCAL_URL=http://127.0.0.1:`
   - `VITE_BACKEND_LOCAL_PORT_URL=8000`
   - `VITE_BACKEND_SERVER_URL=http://127.0.0.1:8000/`
4. `npm run dev` (mode `dev`) → **5173**. También `stage` / `start` (prod) y builds `build:stage` / `build:prod`.

### Vector store / DB

- Vector: **FAISS en disco** (no Chroma/Pinecone). Índices regenerables desde KB.
- Relacional: **PostgreSQL** (`postgresql://USER:PASS@HOST:PORT/DB`).

---

## 4. Comunicación front ↔ back

- **Protocolo:** HTTP REST únicamente. **No hay WebSocket de aplicación** (solo HMR de Vite).
- **Base URL front:** si `hostname === 'localhost'` → `VITE_BACKEND_LOCAL_URL` + `VITE_BACKEND_LOCAL_PORT_URL`; si no → `VITE_BACKEND_SERVER_URL`.
- **Auth:** header `Authorization: Bearer <jwt>`; algoritmo RS256; exp ~10800 s.
- **CORS:** `App/config/cors.py` usa solo `CONECTION_FRONT` (ej. `http://localhost`) **sin puerto**. El front corre en `:5173` → posible fricción CORS en navegador (hay que verificar en runtime).
- Swagger: `http://localhost:8000/mi-swagger`.

### Endpoints principales (backend)

| Prefijo / ruta | Uso |
|----------------|-----|
| `POST /answer/` | Chat RAG (JWT) |
| `POST /generate_report/` | Reporte sobre memoria en RAM |
| `/user/*` | register, login, recover/change password, activate, Google |
| `/user_management/*` | CRUD usuarios, password |
| `/management/*` | KB: categorías, docs, aliases, reload |
| `/chat_history/*` | últimos chats / chat |
| `/metrics/*` | tokens/día, categorías, conversaciones, docs viejos |
| `/faqs/*` | generate/get/update/delete |
| `/reports/*` | listar/crear reportes PDF |

Front chat: `BotPetition.jsx` → `POST /answer/`.

---

## 5. Estado Docker

**Semáforo: ROJO** para “sistema completo listo para compartir/levantar con un comando”.

Justificación:

- Hay `Dockerfile` + `Docker-compose.yml` en **ambos** proyectos, pero **separados**.
- Back compose: `backend:8000` + `postgres:15` (password hardcodeada `1234`, DB `elMisio_db`), network **`elmisio_net` EXTERNAL** (hay que `docker network create` a mano).
- Front compose: solo servicio en **:80** (nginx tras `npm run build:stage`).
- **No** hay compose raíz front+back+db+volumenes FAISS/KB.
- Back Dockerfile **copia `.env` y `App/keys` al image**; CMD `start-stage-ci.sh` (orientado CI/stage, no dev local limpio).
- Inconsistencias: compose espera `.env` y DB `elMisio_db`/pass `1234`; `.env.dev` local usa `db_chatbot`/pass distinta; front build fijado a **stage**.
- `.gitignore` del back lista `Dockerfile` y `.gitlab-ci.yml` (raro), pero **igual están trackeados** en el repo.

Parcialidad = amarillo a nivel “hay artefactos”; para el objetivo de tesis/compartir stack = **rojo**.

---

## 6. Riesgos Git / seguridad (priorizados)

1. **CRÍTICO — Secrets en disco (`.env.dev`):** contiene `GROQ_API_KEY`, `SMTP_PASSWORD` (Gmail app password), `DB_PASSWORD`, email real. Está en `.gitignore` (`.env.dev/.stage/.prod`) y **no** aparece trackeado; igual hay que **rotar** esas claves (exposición local / copias / historial).
2. **ALTO — Front `.env` no ignorado:** `.gitignore` solo cubre `.env.dev|.stage|.prod`. Estado actual: untracked `?? .env` → un `git add .` lo sube.
3. **ALTO — Keys JWT en disco:** `App/keys/private.pem` y `public.pem` existen; carpeta en gitignore. Dockerfile **las copia a la imagen**.
4. **ALTO — Compose con password `1234`** en claro en repo.
5. **MEDIO — `clasificador.pkl` trackeado** en Git.
6. **MEDIO — Remotes institucionales GitLab Silicon Misiones** (`gitlab.siliconmisiones.gob.ar/.../elmisio/{backend,frontend}.git`). Branches back: `DIF-3936-...` (actual), `dev`, `main`, `staging`, otras DIF-*. Front actual: `dev`.
7. **MEDIO — Repos `.git` anidados:** `ChatBot_ElMisio-GitLab\.git` + `backend\.git`; front solo en `frontend\.git`.
8. **MEDIO — Alcance legal:** código de Digital Factory / Silicon Misiones; subir a GitHub privado de tesis requiere acuerdo de uso (prototipo investigación ≠ republicar producto).
9. **BAJO — Telegram:** código lee `TELEGRAM_TOKEN` / `TELEGRAM_CHAT_ID`; **no** están en `.env.dev` actual (notify falla en try/except).
10. **BAJO — README incompleto** y script de arranque con bug de variable de entorno.

**No inventado / no hallado:** no hay `.env.example`; no hay evidencia de WebSocket de chat; `email.py` router vacío.

---

## 7. Plan de acción Docker (pasos)

1. Crear **monorepo o carpeta raíz** `docker/` con un solo `docker-compose.yml`: servicios `db`, `backend`, `frontend` (+ opcional `mailhog` para SMTP de prueba).
2. Network **interna** del compose (eliminar `external: true`).
3. Variables solo por `env_file` / secrets; **nunca** copiar `.env` real ni PEM al Dockerfile de build; montar keys en runtime o generar en entrypoint.
4. Alinear nombres DB (`DB_HOST=db`, mismo `POSTGRES_*` y `DB_*`).
5. Backend: CMD uvicorn `0.0.0.0:8000`; volumen para `base_conocimiento_*` y `faiss_index` (o rebuild de índices al start).
6. Frontend: build arg `VITE_BACKEND_SERVER_URL=http://localhost:8000/` (o proxy nginx → backend).
7. Nginx front: proxy `/api` → backend para evitar CORS.
8. Documentar: `docker network` ya no necesario; `docker compose up --build`.
9. Añadir healthchecks Postgres y wait-for-db en back.
10. (Opcional) perfil `dev` con hot-reload vs `prod` multi-stage.

---

## 8. Plan GitHub privado (Isaac + Mauricio)

1. **Aclarar permiso** Silicon Misiones / tutor: qué se puede copiar (ideal: subset RAG + dataset + harness de experimentos).
2. **Rotar** GROQ, SMTP app password, JWT keys, passwords DB; invalidar tokens Telegram si existieron en otros envs.
3. Decidir estructura:
   - **Recomendado tesis:** 1 repo privado monorepo `elmisio-tesis/` con `backend/`, `frontend/`, `experiments/`, `docker-compose.yml`, sin historial GitLab.
   - Alternativa: 2 repos privados (más fricción).
4. **No clonar a ciegas el historial GitLab** (puede traer secretos viejos). Preferir export limpio de código + `git init` nuevo.
5. Fortalecer `.gitignore`: `.env`, `.env.*`, `!.env.example`, `App/keys/`, `Dependencies/`, `node_modules/`, `faiss_index/`, `*.pem`, venv, logs, reportes.
6. Crear `.env.example` (front y back) con claves vacías y comentarios.
7. Quitar o no incluir: secrets, PEM, `.env.dev`, posiblemente UI admin/Telegram si supera alcance.
8. `gh repo create ... --private` → add Isaac y Mauricio como collaborators.
9. Primer commit limpio + README de arranque (compose + experimentos).
10. No pushear `Dependencies/`, `node_modules/`, ni índices FAISS enormes si se regeneran.

Comandos tipo (cuando toque ejecutar):

```bash
gh repo create elmisio-tesis --private --source=. --remote=origin
gh repo add-collaborator USER_ISAAC
gh repo add-collaborator USER_MAURICIO
```

---

## 9. Bloqueadores / desconocidos

- **Permiso institucional** para publicar en GitHub (aunque sea privado).
- CORS real con front `:5173` vs origin sin puerto: no verificado en runtime aquí.
- Keys PEM: existen en disco; no se auditó si alguna vez se commitearon en ramas remotas antiguas.
- Telegram/Google OAuth: dependencia de credenciales no presentes en `.env.dev` local.
- `start-dev.sh` en Windows (bash/Git Bash/WSL) — entorno del usuario no documentado.
- Compose back vs `.env.dev`: nombres DB/password distintos → Docker “tal cual” **no** levanta igual que el dev local.
- Para tesis: falta el **harness modular de estrategias de reducción de tokens + RAGAS** que pide `main.tex`; este repo es el **sistema completo**, no el prototipo experimental del anteproyecto.
- Estado de readiness tesis como “ejecución del anteproyecto”: **base de caso lista (ElMisio/RAG/dataset); ejecución experimental del TFC aún no encapsulada** en este código tal como está.

---

**Veredicto breve:** sistema conversacional institucional maduro y operable en local con venv + Postgres + npm; Docker incompleto; seguridad de secretos a remediar antes de cualquier push; para la tesis sirve como **plataforma/caso ElMisio**, no como entregable final del prototipo comparativo de reducción de tokens.