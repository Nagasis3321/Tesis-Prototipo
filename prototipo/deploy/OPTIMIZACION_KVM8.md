# Optimización ElMisio → KVM 8 (ordenación de recursos)

## Admin modular (ciclo 2 — orquestador + workers por rol)

Overlay canónico: `docker-compose.admin.yml` con `TESIS_COMPOSE_ADMIN=1`.

| Contenedor | N | CPU | RAM | Rol |
|------------|---|-----|-----|-----|
| api | 1 | **3.0** (shares 2048) | **6g** | HTTP, admit, LLM, Lab, RAGAS/persist en background; S4/S5 remotos |
| worker-s4-a/b | 2 | **1.0** c/u (shares 256) | **2g** | retrieve (0.3 CPU-s por 4 consultas) |
| worker-pruning | 1 | **1.0** (shares 512) | **3g** | prune + rerank |
| worker-llmlingua | 1 | **2.2** (shares 1024) | **7g** | pool 6 |
| worker-summarization | 1 | **3.5** (shares 1024) | **8g** | DistilBART (≈8 CPU-s por job); RAM para modelo multilingüe |

Reparto 2026-12-07: la API con 1.5 CPU quedaba throttled en ~25 % de los períodos CFS (6.5 s de espera en 4 consultas) y el
trabajo de fondo (RAGAS, persistencia) frenaba la consulta siguiente (~120 ms hasta el primer byte con consultas seguidas).
Con 3.0 CPU el throttling bajó a ~0.5 s. Medir con `cpu.stat` (`nr_throttled`, `throttled_usec`) dentro de cada contenedor.

Flags API: `TESIS_S4_REMOTE=1`, `TESIS_PRUNING_REMOTE=1`, `TESIS_LLMLINGUA_REMOTE=1`, `TESIS_SUMMARIZATION_REMOTE=1`, `TESIS_ARM_COMPUTE_CACHE=1`.

Cupos: `COMPARE_MAX/CPU=6`, `S4_INFLIGHT=8`, `S5_GLOBAL/HEAVY=6`, `ANYIO_THREADS=16`, Anthropic=10.

**ArmComputeRecord** (`tesis.arm_compute.v1`): en HIT solo se copian tiempos/artefactos de servidor (retrieve/reduce/contextos). Likert/puntuación del usuario **siempre nueva**.

Compose:

```bash
docker compose -f docker-compose.yml -f docker-compose.vps.yml \
  -f docker-compose.npm.yml -f docker-compose.kvm8.yml \
  -f docker-compose.admin.yml up -d --build
```

Observability (opcional, `TESIS_COMPOSE_OBS=1` en `.vps_profile`): sumá `-f docker-compose.observability.yml` (Alloy→Loki, Grafana en `127.0.0.1:3000` vía túnel SSH). Labels: `role`/`level`/`compose_*` (sin `corr_id` como label). Dashboards: `tesis-overview`, `tesis-explore`. Presupuesto extra ≈ Alloy 256 MiB + Loki 768 MiB + Grafana 256 MiB.

## Admin v2 (ciclo 1 — referencia histórica)

Antes del modular, el API llevaba S4+pruning locales (5.0 CPU / 14g) y solo LL/summ en workers. Sustained referencia Admin v2: `20261202-024228` (p50 45.4s, err 2.3%). Monolito: `20261201-205531` (p50 25.9s).

## Qué consumía más / por qué sobraba CPU

1. **S5 CPU**: LLMLingua-2, DistilBART, pruning (torch) — encapsulados, pero un solo `HEAVY_S5_MAX` serializaba familias distintas
2. **Cupo compare retenido durante Haiku/SSE** — núcleos idle con slots “ocupados”
3. **Boost torch a 6** con N heavies >1 — pelea de `set_num_threads` a nivel proceso
4. **Singletons HF sin mutex** — subir paralelismo sin locks era inseguro

## Cambios (golpe grande)

| Área | Cambio |
|------|--------|
| Familias S5 | Cupos `TESIS_S5_SLOTS_{LLMLINGUA,PRUNING,SUMMARIZATION}` + `TESIS_S5_GLOBAL_MAX` |
| CPU vs LLM | `TESIS_COMPARE_CPU_INFLIGHT` (libera tras S5) + `TESIS_COMPARE_LLM_INFLIGHT` |
| Threads | base=heavy=**2** (sin boost agresivo en paralelo) |
| Mutex | Inferencia serializada por instancia (PromptCompressor, MiniLM, DistilBART, CE) |
| Métricas | `s5_family`, `heavy_wait_ms`, `torch_threads_effective`, `cpu_slot_released_before_llm` |

## Knobs agresivos (empujar CPU + pacear Haiku)

| Knob | Valor |
|------|-------|
| `TESIS_S5_GLOBAL_MAX` / `TESIS_HEAVY_S5_MAX` | 8 |
| slots llmlingua / pruning / summarization / rerank | **3** / **4** / **2** / **2** (inferencia HF real, no Lock=1) |
| `TESIS_COMPARE_CPU_INFLIGHT` | 8 |
| `TESIS_COMPARE_ADMIT_QUEUE` | 2 (luego `COMPARE_BUSY` / reintentar en minutos) |
| `TESIS_COMPARE_LLM_INFLIGHT` | 16 (por compare; blando) |
| `TESIS_ANTHROPIC_MAX_INFLIGHT` | **10** (por `llm.complete`) |
| `TESIS_ANTHROPIC_MAX_RETRIES` | 5 (+ Retry-After / jitter) |
| torch / OMP | 2 / 2 |
| `ANSWER_CACHE` | 0 |
| S4 / S5 cache | 1 / 1 |
| API cpus / mem | 7.2 / 24g |

Nota: el Lock exclusivo de MiniLM en pruning se reemplazó por un semáforo de
inferencia alineado a `TESIS_S5_SLOTS_PRUNING` (antes slots>1 no usaban CPU).

## Barrido grueso → fino

Tras desplegar este código en el KVM8:

```powershell
$env:PROTOTIPO_RAGAS_SWEEP="0"
$env:TESIS_VPS_SSH="isaac@189.24.33.28"
$env:TESIS_VPS_SSH_KEY="$env:USERPROFILE\.ssh\id_ed25519_kvm8"
py -3 prototipo/deploy/scripts/vps_prepublic/run_prepublic.py `
  --profile ladder --api-only -y --steps 8,12,15 --max-concurrency 15 `
  --base https://tesis.ibstudio.tech/api
```

Criterio: maximizar **N_max** con p95 ≤ 90 s; empujar **cpu_norm_p95** hacia ~90% subiendo slots pruning/global.

1. Si CPU &lt;70% y p95 holgado → subir `GLOBAL_MAX` / `SLOTS_PRUNING`
2. Si 502/429 Haiku → bajar `TESIS_ANTHROPIC_MAX_INFLIGHT` (no solo compare LLM)
3. Grid fino ±1 alrededor del mejor; validar terna pesada + `--stream`

Corridas: (A) `identity,truncate_chars,pruning` (B) `identity,pruning,llmlingua2`

**Hallazgos 2026-11-30 (post cupo-por-llamada + pruning×8):**

| Corrida | S5 cache | N=8 | cpu_norm_p95 | Nota |
|---------|----------|-----|--------------|------|
| GLOBAL/PRUNING=8, anth=10 | 1 | FAIL p95~106s + 1×502 | ~42% | Haiku ráfaga contenida en reintento |
| idem | **0** | FAIL p95~125s hard, **err=0** | ~44% (max~48%) | Más S5 real; CPU media baja porque Haiku ocupa gran parte del wall |

Tope ~90% **promedio de oleada** no aparece con compare completo: mientras se espera Haiku la CPU cae. Para saturar hay que medir fase S5 sola o terna con 2–3 heavies (`pruning`+`llmlingua2`). El cupo `TESIS_ANTHROPIC_MAX_INFLIGHT` sí cortó la lluvia de 502.

**Punto dulce N_max:** aún sin PASS en 8 con estos knobs (p95). Seguir bajando cola Haiku (anth 6–8) o acortar S5 (cache 1) según el objetivo (latencia vs CPU).

## Hallazgo 2026-12-01 (estrés 5m / 15m)

- FAIL por **p95 wall ~119–129s** (SLO 90s / hard 120s), **err=0**.
- `answer_from_t0` de brazos ~2–16s vs wall HTTP 40–130s → el exceso no era S5/Haiku sino **`LabStore.mutate`**: lock global + `load_state` + rewrite de todas las traces.
- Mitigación: cache en proceso + persistencia diferencial; `PROTOTIPO_RAGAS_SWEEP=0` en KVM8 (el sweep pelea el lock y, sin créditos Anthropic, solo falla).
- Bloqueo operativo actual: **créditos Anthropic agotados** (`credit balance is too low`) — hay que recargar antes de revalidar capacidad.

## Ajuste paralelo 2026-12-01 (mismo proceso, más hilos)

| Knob / cambio | Valor |
|---------------|-------|
| `TESIS_ANYIO_THREADS` | 64 (más compares sync concurrentes) |
| `TESIS_S4_EXECUTOR_WORKERS` | 8 (pool compartido BM25∥FAISS / historial) |
| torch / OMP | **2 / 2** |
| `TESIS_S5_GLOBAL_MAX` / pruning | **8 / 4** |
| `TESIS_LAB_DEFER_COMPARE_PERSIST` | **1** (mutate fuera del wall; choice espera Future) |

Probe in-container: 3 retrieves en paralelo → `max_inflight=3`, speedup ~1.3× (PASS).

## Guardas de respuesta + summarization (2026-12-07)

- `generation/answer_guard.py` (usado por compare sync, compare stream, chat y `iter_llm_text_chunks`):
  - **pre-LLM**: contexto vacío / casi vacío / repetitivo / solo la pregunta → «Eso no figura en la información disponible.» **sin llamar al LLM** (`extras.answer_guard="pre_llm"`, `llm_skipped=True`, 0 tokens). No actúa en charla (la resuelve el filtro local), ni con historial que ya trae respuesta, ni con `EchoLlmClient`.
  - **post-LLM**: respuesta ≈ pregunta (difflib ≥ 0.85) → misma frase (`extras.answer_guard="post_llm"`; conserva tokens/latencia reales gastados).
- `_is_degenerate_summary(summary, query, origin)`: ahora detecta eco aproximado, texto en inglés, arranque con la pregunta, basura `¼½¾`, bucles y poca coincidencia con la fuente. Si falla → piso extractivo con scorer `tramite` + priorización de hechos (sigue siendo `rerank_then_summarization`).
- DistilBART ~5 s no es cola: el decoder es secuencial (~40 ms/token × hasta 128). **Sin recortar `max_new_tokens`**: early-stop si el prefijo ya es basura (`Question:`/inglés) + worker summ con 2 slots × 3 hilos (antes 4×2 pelean CFS).
- Modelo de summarization: se evaluó mT5-XLSum y Qwen2.5-0.5B/1.5B contra DistilBART en 8 consultas reales → **se mantiene DistilBART** (mT5 alucina; Qwen es 4–6× más lento y deja de ser compresión).

## Arranque

```bash
bash ~/Tesis-Prototipo/prototipo/deploy/scripts/vps_update.sh
# o patch: kvm8_deploy_parallel.sh
```

## Qué no tocar (anti-tesis)

Answer-cache gold para fingir N_max, multi-worker uvicorn, cambiar params S5 (`target_tokens` / `keep_ratio`), réplicas de modelo en RAM (salvo evidencia post-barrido).
