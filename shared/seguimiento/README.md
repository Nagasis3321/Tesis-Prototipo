# Seguimiento — Pendiente / Realizado

Registro **general** del TFC: qué falta y qué ya se hizo.

Cuando pregunten *«¿qué falta?»* o *«¿qué cambios aplicar?»*, los agentes deben leer:

1. `pendiente.yaml` (fuente machine-readable)
2. `board.md` (vista humana por macro-fases)
3. `realizado.yaml` (historial de lo movido)

## Macro-fases (orden de trabajo)

1. **Investigación** — biblio, estado del arte  
2. **Métodos y bibliotecas** — técnicas, frameworks, adaptabilidad, metodología  
3. **Implementación adaptando ElMisio** — DataSet, prototipo RAG, módulos, UI evaluación  
4. **Experimentación y análisis** — cuantitativo, cualitativo, overhead  
5. **Cierre** — informe y entrega  

Las 13 actividades del cronograma viven como ítems en `pendiente.yaml` / `realizado.yaml`.

## Cómo mover un ítem (humano o agente)

Ver `../processes/seguimiento-pendiente-realizado.md` y plantilla `../templates/mover-seguimiento.md`.

Regla: **no borrar historial** — al completar, el ítem sale de `pendiente.yaml` y entra en `realizado.yaml` con fecha, autor y evidencia.
