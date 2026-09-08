# Proceso normativo — Seguimiento pendiente ↔ realizado

**Estado:** `activo`  
**Obligatorio** cuando se complete un paso del cronograma, un hito de macro-fase, o un ítem de infra listado en `seguimiento/pendiente.yaml`.

## Para qué existe

Responder con datos (no memoria de chat) a:

- «¿Qué falta realizar?»
- «¿Qué cambios se podrían aplicar ahora?»
- «¿En qué fase estamos?»

Fuente: `shared/seguimiento/pendiente.yaml` + `board.md` + `realizado.yaml`.

## Lectura obligatoria

Si el usuario pregunta por pendientes o próximos pasos:

1. Leer `shared/seguimiento/pendiente.yaml` → `estado_actual` e `items`
2. Leer `shared/seguimiento/board.md`
3. Opcional: `realizado.yaml` para no proponer lo ya hecho
4. Responder priorizando la **macro-fase activa** (hoy: investigación → luego métodos/bibliotecas → luego implementación ElMisio)

## Al completar un paso / cambio

1. Identificar el `id` (p. ej. `C1`, `INFRA-2`).
2. Verificar `criterios_cierre` del ítem.
3. **Mover** el ítem:
   - Quitar (o marcar y luego quitar) de `pendiente.yaml`
   - Agregar entrada en `realizado.yaml` con: `id`, `completado` (fecha), `autor`, `resumen`, `evidencia[]`
4. Actualizar `pendiente.yaml` → `estado_actual` (nuevo `foco_id` / `macro_fase_activa`).
5. Actualizar `board.md` (tabla de macro-fases + sección “Ahora”).
6. Actualizar `shared/state/current.yaml` (`fase_cronograma_n`, `fase_nombre`, `fase_estado`).
7. Dejar entrada en `Cambios/Isaac_Terleski.md` o `Cambios/Mauricio_Velazquez.md`.
8. Usar plantilla `shared/templates/mover-seguimiento.md` si ayuda.

## Qué no hacer

- No inventar ítems del cronograma que no existan en la Tabla 2 (sí se pueden agregar subtareas bajo un C# o en `infra_colaboracion`).
- No saltar de investigación a implementación pesada de ElMisio sin dejar constancia de C2/C3/C5 (salvo decisión humana explícita registrada en Cambios/).
- No borrar entradas de `realizado.yaml`.

## Relación con otros logs

| Recurso | Qué registra |
|---------|----------------|
| `seguimiento/*` | Plan vivo: pendiente vs hecho (cronograma + infra) |
| `Cambios/*.md` | Bitácora diaria de desarrollo (quién/qué/por qué) |
| `anteproyecto/changelog.md` | Solo cambios del PDF/recurso Anteproyecto |

Los tres se actualizan cuando corresponde; no se sustituyen entre sí.
