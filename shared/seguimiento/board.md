# Board de seguimiento (vista humana)

**Actualizado:** 2026-12-05  
**Fuente de verdad machine-readable:** `pendiente.yaml` + `realizado.yaml`  
**Cronograma canónico:** `../anteproyecto/tablas/tabla-02-cronograma.yaml`

---

## Orden de trabajo (macro-fases)

| # | Macro-fase | Estado | Notas corte 1.2 |
|---|------------|--------|-----------------|
| 1 | Investigación | avanzado | C1 catálogo + glosario en EjecucionTesis |
| 2 | Métodos y bibliotecas | avanzado | C3/C5 docs en `Bibliografia/EjecucionTesis/` |
| 3 | Implementación ElMisio | **activo** | Prototipo 1.2 + soft-route duro + filtro pre-S5 |
| 4 | Experimentación | pendiente | OE5–OE7 no abiertos |
| 5 | Cierre | pendiente | Informe final |

---

## Ahora (foco)

1. **Cerrar smoke VPS** de contextos RAG coherentes (EMSA/ATM).
2. **FASE 2 feedback** — ajustar umbrales/keywords según opinión del tester.
3. Luego **OE5 campaña** con técnicas congeladas (C3) y protocolo C5.

---

## Infra / colaboración

VPS KVM8 + workers modulares (`docker-compose.admin.yml`). Soft-route/filtro: env en API y `worker-s4-*`.
