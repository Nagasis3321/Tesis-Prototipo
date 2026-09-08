# Plantilla — Entrada de cambio (change-entry)

Copiar al inicio de `shared/anteproyecto/changelog.md` (o al log correspondiente). Completar todos los campos.

```markdown
## [AAAA-MM-DD] Título breve del cambio

- **Tipo:** actualizacion_pdf | correccion | ampliacion | resync | otro
- **Agente / autor:**
- **Fuente:** (path del PDF u otra fuente)
- **SHA-256 anterior:**
- **SHA-256 nuevo:**
- **Resumen:**
  - …
- **Docs afectados:**
  - path/relativo.md
- **Pendientes / `pendiente_confirmacion`:**
  - …
```

## Reglas

- Append-only: no reescribir entradas viejas.
- Si solo cambia un documento, no regenerar toda la carpeta.
- Tras el cambio: actualizar `meta.yaml` y, si aplica, `index.yaml` y `state/current.yaml`.
