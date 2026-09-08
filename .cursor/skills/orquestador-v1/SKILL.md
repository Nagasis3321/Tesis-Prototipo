---
name: orquestador-v1
description: >-
  Orquesta verificación del prototipo V1 (deuda, stack Docker, campaña 15
  preguntas / 3 testers, persistencia Postgres) antes de subir a GitHub o
  desplegar en VPS. Use when the user asks for orquestador V1, gate de
  despliegue, campaña de 15 preguntas, listo para VPS/testers, o auditoría
  pre-release del prototipo.
---

# Orquestador V1 — gate pre-GitHub / VPS

## Rol

Sos el **orquestador**. No hagas todo vos solo: lanzá **mínimo 3 subagentes en paralelo** y después consolidá.

| Agente | Tipo | Misión |
|--------|------|--------|
| A — Deuda / huecos | `explore` thorough | TODOs, stubs S5, auth, UI incompleta, bloqueadores 3 testers |
| B — Salud Docker | `shell` | compose ps, `/v1/health`, `/v1/runtime`, VHDX en D: (Windows) o disco datos, Postgres `lab_*`, Redis, front |
| C — Campaña 15Q | `generalPurpose` o `shell` | 3 testers × 5 preguntas, Likert + restart API, conteos SQL |
| D (opcional) — VPS | `explore` | checklist compose/.env para producción |

## Campaña canónica (15 preguntas)

Ejecutá desde la raíz del workspace:

```bash
py -3 prototipo/deploy/scripts/orquestador_v1_campaign.py
```

Requisitos: stack `prototipo/deploy/docker-compose.yml` arriba; `TESIS_ADMIN_*` y `TESIS_JWT_SECRET` en `prototipo/.env` (cargados por el API).

El script:

1. Login admin → invita 3 participantes (o reutiliza si pasás `--reuse`).
2. Consent + profile + assign por tester.
3. 5× `POST /v1/chat` + Likert por tester (15 totales).
4. Cuenta filas `lab_traces` / `lab_participants` / `lab_audit_log`.
5. `docker restart` del servicio `api` y re-cuenta (persistencia volumen `pg-lab`).

## Criterio PASS V1 (tests iniciales)

- Health: `db_ok` y `redis_ok`.
- 15 chats HTTP 200 y ≥15 traces nuevas (o totales coherentes).
- Tras restart API (y idealmente postgres), mismos conteos en Postgres.
- Informe de deuda sin **bloqueadores** abiertos (o documentados con workaround).

## Salida al usuario

1. Veredicto: **LISTO / LISTO CON DEUDA / BLOQUEADO**.
2. Tabla breve de agentes A–C (PASS/FAIL).
3. Conteos SQL antes → después → post-restart.
4. Top acciones antes de `git push` / VPS (secrets, quitar bind mount, passwords).
5. No pegues secretos (`.env`, API keys, passwords) en el chat ni en commits.

## Prohibido

- Commitear `prototipo/.env` o claves.
- Borrar el volumen `pg-lab` en una corrida de verificación.
- Marcar LISTO si falló la campaña o la persistencia.
