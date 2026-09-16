# Informe orquestador V1 — gate pre-GitHub / VPS

> Histórico del 2026-09-08. El corte vigente es **1.2** (campaña local 5 testers × 5 gold, Likert sin clonar `last_turn`). No uses este archivo como checklist de deuda actual: S5 ya no está en stubs.

Fecha de corrida local: 2026-09-08.

## Veredicto

**LISTO CON DEUDA** para tests iniciales con 3 testers vía Docker.

- Stack: api / web / postgres / redis healthy.
- Persistencia Postgres (volumen `pg-lab`): **PASS** (48 traces / 15 participants tras recreate).
- Campaña 15 preguntas (3×5): **PASS** (`orquestador_v1_campaign.py`).
- Claude: clave cargada desde `prototipo/.env` tras fix de compose (antes el host vacío la pisaba).

## Agentes lanzados

| Agente | Misión |
|--------|--------|
| A | Deuda técnica / huecos / bloqueadores |
| B | Salud Docker + endpoints |
| C | 15 preguntas + persistencia |
| D | Checklist VPS |

Artefactos en repo:

- Skill: `.cursor/skills/orquestador-v1/SKILL.md`
- Script: `prototipo/deploy/scripts/orquestador_v1_campaign.py`
- VPS: `prototipo/deploy/VPS-V1.md`

## Campaña (evidencia)

| Métrica | Antes | Después | Post-restart/recreate |
|---------|------:|--------:|----------------------:|
| lab_traces | 24 | 45 | 48 |
| lab_participants | 12 | 15 | 15 |
| chats HTTP 200 | — | 15/15 | — |

Testers creados en la campaña: `P-1013`, `P-1014`, `P-1015`.

## Deuda aceptable (no bloquea 3 testers)

- (Histórico 2026-09-08) Técnicas S5 de papers en stubs — **superado en 1.2** (catálogo extractivo offline).
- Compare ciego y gold: existen; la campaña usó chat+likert.
- Bind mount `prototipo/` en compose: útil en dev; **comentar en VPS**.
- Postgres/Redis publicados en host: OK en lab local; endurecer en VPS.
- Credenciales demo (`tesis:tesis`, admin local): **cambiar antes de producción**.

## Consolidado agentes (2026-09-08)

| Agente | Resultado |
|--------|-----------|
| [Salud Docker](60c87298-cb76-4e23-af3b-e7fb687dfcb0) | Stack OK; ragas missing (no bloquea chat) |
| [Deuda/huecos](3820c72c-3bd4-429d-83b6-f8ec9c55be49) | OK con deuda; bloqueadores: seed demo, secretos, FP KB |
| [Checklist VPS](64e94f87-7d21-41e3-880d-5fbd08c31445) | Checklist listo; endurecer puertos/secretos en VPS |
| [15Q compare+persistencia](d3414020-fe54-484c-923b-67668c91a569) | PASS: 15 compare+choice+likert; sobrevive restart API **y** Postgres |
| Campaña chat (script local) | PASS 15/15 chat+likert + persistencia |

Nota: la campaña del agente usó `identify` + compare ciego (P-1010/11/12); el script local usó invite admin + chat (P-1013/14/15). Ambas confirman volumen `pg-lab`.

### Follow-up aplicado

- Quitado `TESIS_LAB_SEED=demo` del compose (solo vía `.env` si hace falta demo).
- Secretos LLM vía `env_file` (sin pisar con host vacío).
- `restart: unless-stopped` en servicios.

## Antes de `git push` / VPS

1. Confirmar que `prototipo/.env` **no** se versiona.
2. En VPS: secretos fuertes + `ANTHROPIC_API_KEY` + sin bind mount.
3. `docker compose -f prototipo/deploy/docker-compose.yml up --build -d`
4. Re-correr: `py -3 prototipo/deploy/scripts/orquestador_v1_campaign.py --base <url-api>`
5. Invitar 3 testers reales (UI o admin) y compartir solo la URL del front.
