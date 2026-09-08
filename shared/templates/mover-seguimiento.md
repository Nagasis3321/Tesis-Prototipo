# Plantilla — Mover ítem pendiente → realizado

```yaml
# 1) Entrada para realizado.yaml
- id: C1   # o INFRA-#
  origen: cronograma   # o infra_colaboracion
  titulo: "..."
  completado: "YYYY-MM-DD"
  autor: Isaac   # o Mauricio
  macro_fase: investigacion
  resumen: >
    Qué se cerró en una o dos oraciones.
  evidencia:
    - path/al/artefacto
  criterios_cierre_cumplidos: true
```

Checklist:

- [ ] Ítem quitado de `seguimiento/pendiente.yaml`
- [ ] Entrada agregada a `seguimiento/realizado.yaml`
- [ ] `estado_actual` / `board.md` / `state/current.yaml` actualizados
- [ ] Entrada en `Cambios/<autor>.md`
