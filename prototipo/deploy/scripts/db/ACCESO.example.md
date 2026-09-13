# Acceso BD lab (plantilla sin secretos)

La guía **con contraseñas** vive solo en el VPS:

```bash
cat ~/ACCESO-TESIS-LAB.md
# o
cat ~/.config/tesis-lab/ACCESO.md
```

Regenerar tras cambiar roles:

```bash
~/Tesis-Prototipo/prototipo/deploy/scripts/db/save_acceso.sh
```

## Desde cualquier lado (navegador)

1. DNS A: `db.tesis.ibstudiosoluciones.cloud` → IP del VPS  
2. NPM → Forward `tesis-adminer:8080`  
3. Abrir la URL → Adminer → PostgreSQL / servidor `tesis-postgres` / user+pass del ACCESO.md  

## DBeaver (cualquier PC)

Usá el túnel SSH **dentro** de DBeaver (pestaña SSH → `isaac@72.61.47.236`) y Main → `127.0.0.1:5433` / `tesis_lab`.

## Refresh

```bash
CONFIRM=BORRAR_TODO ~/Tesis-Prototipo/prototipo/deploy/scripts/db/refresh_lab.sh
```
