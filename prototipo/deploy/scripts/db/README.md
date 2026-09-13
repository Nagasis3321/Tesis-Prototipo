# Acceso y backups — Postgres lab (VPS)

## Guía completa (ingreso + refresh)

En el VPS (incluye contraseñas, chmod 600):

```bash
cat ~/ACCESO-TESIS-LAB.md
```

Regenerar: `./save_acceso.sh`

## Credenciales (solo en el VPS)

```bash
cat ~/.config/tesis-lab/db.env
```

## Desde cualquier navegador (Adminer)

URL prevista: `https://db.tesis.ibstudiosoluciones.cloud`  
NPM: Forward Hostname `tesis-adminer` · Port `8080` · SSL on.  
Login: sistema PostgreSQL, servidor `tesis-postgres`, user/pass de `ACCESO.md`.

| Uso | Usuario | Dónde |
|-----|---------|--------|
| App + cambios | `tesis` (RW) | Docker / DBeaver con cuidado |
| Solo ver tablas | `tesis_ro` (RO) | DBeaver diario |
| Host vía túnel | `127.0.0.1:5433` | Nunca abrir a internet |

## Entrada desde tu PC (túnel + DBeaver)

PowerShell:

```powershell
ssh -i $env:USERPROFILE\.ssh\id_ed25519_isaac -L 5433:127.0.0.1:5433 isaac@72.61.47.236
```

O: `prototipo/deploy/scripts/db/open_tunnel.ps1`

DBeaver → PostgreSQL → Host `127.0.0.1` Port `5433` DB `tesis_lab` → usuario `tesis_ro` o `tesis`.

## Shell en el VPS

```bash
cd ~/Tesis-Prototipo/prototipo/deploy/scripts/db
./db_shell.sh        # escritura
./db_shell.sh ro     # solo lectura
```

## Backups

- Carpeta: `~/backups/tesis-lab/`
- Contenedor `tesis-db-backup`: cada día a **00:05 America/Sao_Paulo** evalúa:
  - si el **día anterior** tuvo mucho tráfico (≥25 traces o ≥5 participantes) → dump;
  - si no, dump cada **4 días**.
- Manual: `./backup_lab.sh manual`
- Credenciales RO/RW: `~/.config/tesis-lab/db.env` (chmod 600)

Opcional en el host (si instalás cron):  
`sudo apt install cron` y el timer de `install_vps.sh`.

## Refresh total (BD 100% libre)

```bash
CONFIRM=BORRAR_TODO ./refresh_lab.sh
```

Hace backup previo, trunca todas las `lab_*`, flush Redis, reinicia API y guarda `tesis_lab_EMPTY_REFRESH.dump`.

Restaurar:

```bash
CONFIRM=RESTAURAR ./restore_lab.sh --empty    # plantilla limpia
CONFIRM=RESTAURAR ./restore_lab.sh --latest   # último backup con datos
CONFIRM=RESTAURAR ./restore_lab.sh /ruta.dump
```
