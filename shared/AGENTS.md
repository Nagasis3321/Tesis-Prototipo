# AGENTS.md — Memoria compartida del proyecto Tesis

**Fuente de verdad para agentes.** Este directorio (`shared/`) es la Project Memory Layer (PML) del TFC de Isaac Lorenzo Terleski y Daniel Mauricio Velázquez.

## DOCUMENTACIÓN IMPORTANTE PARA AGENTES — OBLIGATORIA

### 0) Lab = exclusivamente KVM8

**Normativo:** `processes/lab-kvm8-obligatorio.md` (+ reglas `.cursor/rules/lab-kvm8-obligatorio.mdc` y `vps-hostinger-acceso.mdc`).

- El **único lab** para deploy, medición, browser tests, logs y compose es el **Hostinger KVM8**: `isaac@189.24.33.28` (8 vCPU / 32 GB).
- URL: `https://tesis.ibstudio.tech`. Repo en host: `~/Tesis-Prototipo`. Perfil: `TESIS_COMPOSE_KVM8=1`.
- **Prohibido** usar el legacy `72.61.47.236` (u otro VPS chico) como lab, o “parchear a la baja” el compose KVM8.
- Si el usuario dice “el VPS” / “el lab” / “Hostinger” → interpretar **KVM8**, **salvo** que indique **explícitamente** otra IP/host.

Sin esa excepción explícita, **todo trabajo remoto de lab es solo KVM8**.

## Regla de entrada obligatoria

**ANTES de trabajar**, leé:

0. `shared/processes/lab-kvm8-obligatorio.md` — **lab exclusivo KVM8** (arriba)
1. `shared/AGENTS.md` (este archivo)
2. `shared/index.yaml` — índice machine-readable de recursos
3. `shared/seguimiento/pendiente.yaml` + `shared/seguimiento/board.md` — **qué falta / foco actual**
4. `shared/state/current.yaml` — fase, blockers
5. Si el trabajo toca el Anteproyecto: `shared/anteproyecto/meta.yaml` y solo entonces los `.md` / tablas necesarios

**Si el usuario pregunta «qué falta», «qué sigue» o «qué cambios aplicar»:**

1. `shared/seguimiento/pendiente.yaml` (`estado_actual` + `items`)
2. `shared/seguimiento/board.md`
3. No inventar la lista: responder desde esos archivos
4. Respetar el orden: **investigación → métodos/bibliotecas → implementación adaptando ElMisio**

**ANTES de trabajar sobre el Anteproyecto**, además:

1. `shared/anteproyecto/meta.yaml` — versión, hash del PDF, estado y fuentes
2. Solo entonces los `.md` / tablas bajo `shared/anteproyecto/` que necesites

**No reinterpretar el PDF en cada sesión.** Usá esta capa. Si el PDF cambió, seguí el protocolo de actualización (abajo).

## Qué hay aquí

| Recurso | Path | Uso |
|---------|------|-----|
| Índice maestro | `index.yaml` | Descubrimiento de recursos |
| **Seguimiento** | `seguimiento/` | Pendiente ↔ realizado (cronograma + infra) |
| Anteproyecto (PML) | `anteproyecto/` | Objetivos, proceso, tablas, stack, roles |
| Código ElMisio | `elmisio/estado-actual.md` | Arquitectura, Docker, riesgos Git, planes |
| Prototipo modular | `../prototipo/README.md` | Puertos S1–S7, patrones, adapters de bibliotecas |
| Estado del proyecto | `state/current.yaml` | Fase actual, blockers |
| Procesos | `processes/` | Flujos operativos entre agentes (incluye **lab-kvm8-obligatorio**) |
| Plantillas | `templates/` | Change entries, handoffs, mover seguimiento |
| Colaboración (fuera de shared/) | `../README.md`, `../Cambios/` | Cómo levantar ElMisio + auditoría diaria |

## Protocolo de actualización del Anteproyecto

Si el PDF en `d:\Tesis\Anteproyecto__Terleski-Isaac__Velaquez-Mauricio.pdf` cambia (o hay una nueva versión):

1. Calcular hash SHA-256 del PDF nuevo.
2. Comparar con `anteproyecto/meta.yaml` → `fuente.pdf_sha256`.
3. Si difiere:
   - Actualizar `meta.yaml` (versión, fechas, hash, `estado`).
   - Añadir entrada **append-only** en `anteproyecto/changelog.md` (usar `templates/change-entry.md`).
   - Actualizar **solo** los docs afectados (objetivos, tablas, proceso, etc.).
   - Actualizar `index.yaml` si cambian paths o descripción de recursos.
   - Actualizar `state/current.yaml` si cambia la fase o hay blockers nuevos.
   - Si cambia el cronograma: sincronizar ítems en `seguimiento/pendiente.yaml`.
4. **No** recrear toda la carpeta ni borrar historial del changelog.

## Convenciones de diseño (PML)

- **AGENTS.md** = protocolo de entrada / source of truth de navegación.
- **YAML** = metadatos e índices machine-readable.
- **Markdown** = contenido humano legible, citando el anteproyecto.
- **Append-only** en `changelog.md`, `Cambios/` y `seguimiento/realizado.yaml`.
- Si un dato **no está** en el PDF/fuentes: marcar `estado: pendiente_confirmacion` (no inventar).
- Idioma: **español**.

## Handoff entre agentes

Al transferir trabajo, completar `templates/agent-handoff.md` y referenciar paths concretos bajo `shared/` (incluir `seguimiento/pendiente.yaml` foco actual).

## Procesos obligatorios al cerrar

### A) Seguimiento pendiente ↔ realizado

**Normativo:** `processes/seguimiento-pendiente-realizado.md`

Si se **completó** un paso del cronograma o un ítem de infra:

1. Mover ítem de `seguimiento/pendiente.yaml` → `seguimiento/realizado.yaml`
2. Actualizar `seguimiento/board.md` y `state/current.yaml`
3. Plantilla: `templates/mover-seguimiento.md`

### B) README + Cambios

**Normativo:** `processes/final-readme-cambios.md`

Todo agente que **modifique** código, docs de colaboración, Docker o `shared/` **DEBE** al cerrar:

1. Revisar si `d:\Tesis\README.md` necesita update.
2. Dejar entrada append-only en el log del autor (`Cambios/Isaac_Terleski.md` o `Cambios/Mauricio_Velazquez.md`).
3. Si no sabe el autor: **preguntar**.
4. No confundir:
   - `anteproyecto/changelog.md` → solo PDF/recurso Anteproyecto
   - `seguimiento/*` → plan vivo pendiente/hecho
   - `Cambios/*` → bitácora diaria de desarrollo

Sin este cierre, el trabajo **no está listo**.

### C) Tests de fases del prototipo (acumulado)

**Normativo:** skill `.cursor/skills/cierre-tests-fases/SKILL.md`

Si el trabajo tocó `prototipo/` (código, tests, adapters, catálogo S5):

1. Ejecutar **todos** los tests de `prototipo/tests` (viejos y nuevos; no recortar con `-m "not elmisio_s4"`).
2. Comando: `py -3 -m pytest prototipo/tests -q --tb=short` (o `scripts/run_suite.py` de esa skill).
3. Inventario de fases: `.cursor/skills/cierre-tests-fases/suite.md` (actualizarlo al agregar S5+).
4. Sin esa corrida reportada, el proceso de prototipo **no está cerrado**.
