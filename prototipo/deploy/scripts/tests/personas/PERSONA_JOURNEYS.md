# Journeys de usuario nuevo

Implementación: `run.py` + `models.py` + `lab_flow.py`.

## 1. Continuo

`register → [×10 gold: compare→choice→likert] → feedback` → `status=complete`.

## 2. Por partes

`register → [×3] → pause → identify(resume) → [×4] → pause → resume → [×3] → feedback`.

Mismo `participant_id` tras cada pausa (persistencia server-side).

## 3. Abandono

`register → [×5 gold] → STOP` (sin feedback) → `status=in_progress`.

## Combinaciones

Ver `../README.md`. Flags: `--personas`, `--mode serial|parallel|stagger`, `--copies`, `--gold-n`, `--pause-s`.
