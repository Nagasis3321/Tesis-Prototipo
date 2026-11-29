# Optimización ElMisio → KVM 8 (capacidad + validez)

## Qué consumía más (antes)

1. **S5 CPU**: LLMLingua-2, DistilBART, pruning/rerank (torch)
2. **3× Haiku** por compare (red)
3. **RAGAS sync** en `POST /v1/compare` y scoring en GET polling
4. **Contención**: OMP/torch=4 + compares sin cupo + lock heavy incompleto
5. **Pausa SSE** artificial; arenas glibc; Redis `allkeys-lru` (riesgo CONV_SEQ)
6. **LabStore O(N)** mutate + snapshot en cada rotación de terna

## Cambios aplicados

| Área | Cambio |
|------|--------|
| CPU | threads=2, cupo compare, RAGAS fuera del path, lock heavy neto |
| RAM | `MALLOC_ARENA_MAX=2`, Redis 768 MB `volatile-lru`, reclaim S5 |
| Datos | `conversation_id` durable, RAGAS sin cruce entre participantes, no overwrite ready |
| Stream | `complete()` sin `last_stream_result` compartido; cupo antes del SSE |
| Métricas | `queue_wait_ms`, `heavy_wait_ms`, `s4/s5_from_cache`, `reduce_ms_orig` en `metrics_json` |
| Cache | S4/S5 ON en prod; ANSWER_CACHE OFF en KVM8; flags para filtrar T_comp |
| Lab | upsert arms incremental; campaign por participante (sin snapshot completo) |

## Perfiles env

| Perfil | ANSWER | S4 | S5 | COMPARE_MAX | Uso |
|--------|--------|----|----|-------------|-----|
| **capacidad** | 0 | 1 | 1 | 4 | Escalera / N concurrente |
| **T_comp** | 0 | 0 | 0 | 2 | Latencia S5 real (o filtrar `s5_from_cache=false`) |
| **demo UX** | 1 | 1 | 1 | 4 | Solo fuera de corte |

## Arranque KVM 8

`vps_update.sh` usa `--env-file prototipo/.env` + overlay kvm8:

```bash
bash ~/Tesis-Prototipo/prototipo/deploy/scripts/vps_update.sh
```

Tras warmup (`models=ready` **y** `questions=ready`):

```powershell
py -3 prototipo/deploy/scripts/vps_prepublic/run_prepublic.py `
  --profile ladder --api-only -y --steps 5,10,15 --max-concurrency 15
```

Durante ladder de capacidad: `PROTOTIPO_RAGAS_SWEEP=0` (o medir CPU del sweeper aparte).

## Protocolo de validación (≥10%)

- Misma 15 GOLD × BIBD; ≥3 reps; descartar 1ª post-deploy
- Primaria: CPU-segundos host / compare
- Secundarias: p95 E2E, `queue_wait_ms`/`heavy_wait_ms` p95, RSS API, `source` RAGAS, conversation_seq monótono
- Filtrar T_comp con `s5_from_cache=false` (o perfil T_comp)
- Stress en BD clonada; no borrar filas del lab real

## S5 T_comp (datos VPS p2 — cuello real)

| Pipeline | T_comp antes | Tras opt. esperada (KVM8) | Qué se tocó |
|----------|--------------|---------------------------|-------------|
| identity / truncate | ~0.04 s | igual | nada (ya OK) |
| pruning | ~12.6 s | ~5–8 s | encode único + heavy threads |
| rerank_then_summarization | ~12.3 s | ~7–9 s | heavy threads (DistilBART) |
| llmlingua2 | ~32.9 s | ~10–16 s | heavy threads 6 + pad-trim + batch 4 |
| rerank_then_llmlingua2 | ~33.7 s | ~11–17 s | idem + rerank batch |

**No se cambió:** `target_tokens=400`, `keep_ratio=0.5`, `top_n`, `max_chars`, modelos ni beams. El texto sigue extractivo/legible; solo baja cómputo.

Vars: `TESIS_TORCH_HEAVY_THREADS=6`, `TESIS_LLMLINGUA2_MAX_BATCH=4`. Base `TESIS_TORCH_NUM_THREADS=2` para no pelear entre compares.

Medir de nuevo: `/v1/lab/research/p2` tras warmup, con `PROTOTIPO_RAGAS_SWEEP=0` en la corrida de T_comp.

## Qué no tocar (anti-tesis)

Answer-cache gold, multi-worker uvicorn, bajar timeout LLMLingua / offline como válido, `synchronous_commit=off`, cambiar params S5/S6 (ratios/ratios), ContentJudge como sustituto silencioso del juez LLM (`ready_fallback` se filtra en reportes).
