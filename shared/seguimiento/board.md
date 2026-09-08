# Board de seguimiento (vista humana)

**Actualizado:** 2026-08-12  
**Fuente de verdad machine-readable:** `pendiente.yaml` + `realizado.yaml`  
**Cronograma canónico:** `../anteproyecto/tablas/tabla-02-cronograma.yaml`

---

## Orden de trabajo (macro-fases)

| # | Macro-fase | Estado | Ítems cronograma | Siguiente acción |
|---|------------|--------|------------------|------------------|
| 1 | Investigación | `en_progreso` | C1 | Continuar revisión biblio (ya hay avance en `Bibliografia/`) |
| 2 | Métodos y bibliotecas | `pendiente` | C2, C3, C5 | Tras cerrar C1: relevar frameworks y definir técnicas |
| 3 | Implementación adaptando ElMisio | `pendiente` | C4, C6, C7, C8 | Tras métodos: DataSet → prototipo → módulos → UI |
| 4 | Experimentación y análisis | `pendiente` | C9, C10, C11 | Tras prototipo modular |
| 5 | Cierre | `pendiente` | C12, C13 | Tras análisis |

---

## Ahora (foco)

1. **C1 — Revisión bibliográfica inicial** (`en_progreso`)  
   Evidencia parcial: `Bibliografia/Anteproyecto/` (mapa, bib, fichas).
2. Después: **C2 — Relevamiento de frameworks y bibliotecas**.
3. Luego: **C3 + C5** (adaptabilidad + metodología) antes de tocar fuerte el código de ElMisio.
4. Recién entonces: **C4 → C6 → C7** (DataSet + prototipo adaptando ElMisio + módulos de reducción).

---

## Infra / colaboración (paralelo, no bloquea la ciencia)

Ítems operativos (Docker unificado, `.env.example`, GitHub privado, roles) están en `pendiente.yaml` bajo `bloque: infra_colaboracion`. No sustituyen el cronograma; facilitan compartirlo.

---

## Cómo leer “qué falta”

- Lista completa pendiente → `pendiente.yaml`
- Ya hecho → `realizado.yaml`
- Pregunta rápida → esta board + `estado_actual` en `pendiente.yaml`
