# DOCUMENTACIÓN IMPORTANTE PARA AGENTES — OBLIGATORIA

## Lab ElMisio = exclusivamente Hostinger KVM8

**Normativo.** Todo agente debe trabajar **solo** sobre el lab KVM8, **salvo** que el usuario indique **explícitamente** otra IP, otro host o el VPS legacy.

### Hecho canónico

| Campo | Valor |
|-------|-------|
| Host | Hostinger KVM8 |
| Capacidad | 8 vCPU / 32 GB |
| SSH | `isaac@189.24.33.28` |
| Clave local preferida | `%USERPROFILE%\.ssh\id_ed25519_kvm8` |
| Repo en el host | `~/Tesis-Prototipo` |
| URL pública | `https://tesis.ibstudio.tech` |
| Perfil compose | `TESIS_COMPOSE_KVM8=1` en `prototipo/deploy/.vps_profile` |
| Overlay | `docker-compose.kvm8.yml` (`cpus: 7.2`, `mem_limit: 24g` en API sin admin) |
| Update | `bash ~/Tesis-Prototipo/prototipo/deploy/scripts/vps_update.sh` |

### Prohibido

- Tratar `72.61.47.236` (u otro VPS chico / legacy) como el lab actual.
- “Parchear a la baja” el perfil KVM8 (`cpus: 1.85`, `mem_limit: 6g`, `TESIS_COMPOSE_KVM8=0`) por confundir el host viejo con el lab.
- Reportar métricas de un host que no sea KVM8 como si fueran del lab.
- Asumir que `nproc==2` en otra IP invalida el KVM8: **verificar siempre `189.24.33.28`**.

### Antes de cualquier trabajo remoto de lab

1. Conectar a **`isaac@189.24.33.28`** (no al VPS legacy).
2. Confirmar hardware: `nproc` ≈ 8 y RAM ≈ 32 GB.
3. Confirmar `TESIS_COMPOSE_KVM8=1` y que el stack usa `docker-compose.kvm8.yml` (y `admin.yml` si aplica paralelismo por familias).
4. Pedir contraseña SSH si no hay clave usable (ver `.cursor/rules/vps-hostinger-acceso.mdc`); no guardar secretos en el repo.

### Lenguaje del usuario

Si el usuario dice “el VPS”, “el lab” o “Hostinger”, interpretar **KVM8 (`189.24.33.28`)** salvo indicación explícita de otra IP o del legacy.

### Excepción

Solo se puede operar sobre otro host si el usuario lo pide **por escrito y de forma explícita** en ese turno (IP/host distinto nombrado). Sin esa excepción, KVM8 es el único lab.

### Reglas Cursor alineadas

- `.cursor/rules/lab-kvm8-obligatorio.mdc` (`alwaysApply: true`)
- `.cursor/rules/vps-hostinger-acceso.mdc` (`alwaysApply: true`)
