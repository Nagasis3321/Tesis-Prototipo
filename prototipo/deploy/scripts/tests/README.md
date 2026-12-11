# Tests VPS — estructura

```text
prototipo/deploy/scripts/tests/
  lib/                 # HTTP, telemetría, preguntas, sync admin, exclude
  sustained/           # comparación de versiones (wall compare)
    run.py
    archive.py
    results/           # COMPARE.md + runs/
  personas/            # journeys modulares de usuario nuevo
    run.py
    models.py
    lab_flow.py
    results/
```

## Sustained (comparar con corridas previas)

Telemetría host: `TESIS_HOST_SAMPLE_MODE=auto|local|ssh`.
En el VPS (recomendado): `export TESIS_HOST_SAMPLE_MODE=local` y
`TESIS_API_CONTAINER=<nombre>` → usa `docker stats` sin SSH.

```powershell
$env:TESIS_HOST_SAMPLE_MODE='ssh'   # desde Windows
$env:TESIS_VPS_SSH='isaac@189.24.33.28'
$env:TESIS_VPS_SSH_KEY="$env:USERPROFILE\.ssh\id_ed25519_kvm8"
py -3 prototipo/deploy/scripts/tests/lib/sync_admin_from_vps.py
py -3 prototipo/deploy/scripts/tests/sustained/run.py `
  --base https://tesis.ibstudio.tech/api --duration-min 5 --rate-min 6 --rate-max 12 -y
```

Histórico: `sustained/results/COMPARE.md`.

## Personas (modulares)

| Persona | Comportamiento |
|---------|----------------|
| `continuo` | 10 gold + likert + feedback → `complete` |
| `partes` | chunks 3+4+3 con pausa + `identify` resume → `complete` |
| `abandono` | 5 gold sin feedback → `in_progress` |

### Invocación

```powershell
# una
py -3 prototipo/deploy/scripts/tests/personas/run.py --personas continuo -y

# combinación
py -3 prototipo/deploy/scripts/tests/personas/run.py --personas continuo,abandono -y

# las tres en paralelo (saturar)
py -3 prototipo/deploy/scripts/tests/personas/run.py --personas all --mode parallel -y

# escalonadas en el tiempo
py -3 prototipo/deploy/scripts/tests/personas/run.py --personas all --mode stagger --stagger-s 90 -y

# N réplicas de cada una
py -3 prototipo/deploy/scripts/tests/personas/run.py --personas all --copies 2 --mode parallel -y

# dry corto
py -3 prototipo/deploy/scripts/tests/personas/run.py --personas partes --gold-n 3 --pause-s 5 -y
```

`--mode serial|parallel|stagger`. Salida en `personas/results/journeys-<id>.json`.

### Simulación 1 h (3 de cada tipo, solapes + solos)

```powershell
py -3 prototipo/deploy/scripts/tests/personas/hour_mix.py `
  --base https://tesis.ibstudio.tech/api -y
```

Agenda: t=0′ tríada · 10′ solo · 18′ dúo · 28′/38′/45′ solos. Telemetría VPS + reporte en `personas/results/hour_mix-*.json`.

### Stress sostenido (más usuarios, olas concurrentes)

```powershell
py -3 prototipo/deploy/scripts/tests/personas/hour_mix.py `
  --profile stress --copies 5 --wave-every-min 5 --per-wave 2 `
  --base https://tesis.ibstudio.tech/api -y
```

Cada 5′ arrancan 2 continuo + 2 partes + 2 abandono (hasta 5 réplicas/tipo ≈ 30 journeys). Pausa partes default 90 s.
