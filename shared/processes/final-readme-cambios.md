# Proceso normativo — README + Cambios (obligatorio)

**Estado:** `activo`  
**Audiencia:** agentes y humanos (Isaac / Mauricio)  
**Idioma:** español

Este proceso cierra cualquier trabajo que modifique código, documentación de colaboración, Docker o la capa `shared/`. Sin cumplirlo, el trabajo **no está listo**.

---

## 1. Disparadores (cuándo ejecutar)

Ejecutar este proceso cuando ocurra **cualquiera** de:

| Disparador | Ejemplo |
|------------|---------|
| Fin de sesión de agente | El agente terminó edits en front/back/shared/docs |
| Fin de jornada humana | Cierre del día con cambios relevantes |
| Antes de PR / push | Hacia GitLab o futuro GitHub privado |
| Cambio de fase | Actualización de `shared/state/current.yaml` o hito del cronograma |
| Cambio que afecta onboarding | Nuevos comandos, vars, puertos, prerrequisitos |

Si solo se leyó el repo sin modificar nada: **no** hace falta entrada en `Cambios/`.

---

## 2. Instrucción explícita a agentes

Todo agente que modifique el repo **DEBE**:

1. Dejar **una entrada append-only** en el log del autor correspondiente:
   - Isaac → `Cambios/Isaac_Terleski.md`
   - Mauricio → `Cambios/Mauricio_Velazquez.md`
2. Si no sabe el autor: **preguntar** (no adivinar).
3. Revisar si `README.md` (raíz) necesita update (comandos, vars, Docker, estructura).
4. Si tocó el recurso Anteproyecto (PDF/meta/tablas): además seguir el protocolo de `shared/AGENTS.md` y `shared/anteproyecto/changelog.md` (es **otro** log).
5. Si se **completó un hito** del cronograma o infra: ejecutar también `processes/seguimiento-pendiente-realizado.md` (mover `pendiente.yaml` → `realizado.yaml`, actualizar `board.md`).

Plantilla de desarrollo: `shared/templates/cambio-desarrollo.md` (= `Cambios/_plantilla-entrada.md`).

---

## 3. Checklist README (raíz `d:\Tesis\README.md`)

Marcar mentalmente / en la entrada de Cambios qué se revisó:

- [ ] Descripción del repo + link a `shared/AGENTS.md`
- [ ] Estructura de carpetas refleja la realidad
- [ ] Prerrequisitos (Python / Node / Docker / Postgres) vigentes
- [ ] Pasos Back (`venv`, `.env.*`, `start-dev.sh` / uvicorn) correctos
- [ ] Pasos Front (`npm i`, `npm run dev`) correctos
- [ ] Variables de entorno: **solo nombres**, sin secretos
- [ ] Estado Docker / plan de unificación actualizado si cambió
- [ ] Reglas Git/secretos (no `.env`, no keys institucionales)
- [ ] Obligación de registrar en `Cambios/`
- [ ] Nota para agentes: leer `shared/AGENTS.md` primero

Si nada de lo anterior cambió con el trabajo de hoy: no forzar un rewrite del README; dejar constancia en la entrada (“README sin cambios”).

---

## 4. Checklist Cambios

- [ ] Autor correcto (Isaac o Mauricio)
- [ ] Archivo correcto bajo `Cambios/`
- [ ] Fecha `YYYY-MM-DD` + título corto
- [ ] Campos: Autor, Ámbito, Qué se hizo, Por qué, Archivos tocados, Cómo verificar, Estado
- [ ] Append-only (no borrar ni reescribir entradas viejas)
- [ ] Paths concretos y verificación ejecutable
- [ ] Estado coherente: `hecho` | `en_progreso` | `bloqueado`

### Quién escribe dónde

| Persona | Log |
|---------|-----|
| Isaac Lorenzo Terleski | `Cambios/Isaac_Terleski.md` |
| Daniel Mauricio Velázquez | `Cambios/Mauricio_Velazquez.md` |

Trabajo conjunto en la misma sesión: una entrada en **cada** log, o una en el log del autor que “firma” y mención explícita del otro en “Qué se hizo”. Preferir transparencia (ambas).

---

## 5. Ejemplos de mensajes / entradas

### Bueno

```markdown
## 2026-08-12 — Fix CORS en FastAPI para Vite local
- Autor: Isaac
- Ámbito: back
- Qué se hizo:
  - Ajusté orígenes permitidos para `http://localhost:5173`.
- Por qué:
  - El front en `npm run dev` fallaba el preflight.
- Archivos tocados:
  - `ChatBot_ElMisio-GitLab/backend/main.py`
- Cómo verificar:
  - Levantar back (`./start-dev.sh` → dev) y front (`npm run dev`); login desde la UI.
- Estado: hecho
```

### Malo (no usar)

```markdown
## hoy — cambios
- hice cosas en el back
- funciona
```

Problemas: sin fecha ISO, sin autor, sin paths, sin verificación, no auditable.

### Bueno (docs / proceso)

```markdown
## 2026-08-12 — Documentar red Docker elmisio_net
- Autor: Mauricio
- Ámbito: docs | docker
- Qué se hizo:
  - Añadí al README raíz el paso `docker network create elmisio_net`.
- Por qué:
  - El compose backend declara la red como external y fallaba el primer `up`.
- Archivos tocados:
  - `README.md`
- Cómo verificar:
  - Leer sección “Estado Docker” del README; comando documentado coincide con `Docker-compose.yml`.
- Estado: hecho
```

### Malo (mezclar logs)

Escribir en `Cambios/` un “resync del PDF del anteproyecto” **sin** tocar `shared/anteproyecto/changelog.md`, o viceversa registrar un fix de React solo en el changelog del anteproyecto.

---

## 6. Relación entre logs (no confundir)

| Recurso | Propósito |
|---------|-----------|
| `Cambios/*.md` | Desarrollo diario: front, back, shared operativo, Docker, README de colaboración, experimentos |
| `shared/anteproyecto/changelog.md` | Cambios del **recurso Anteproyecto** (PDF, meta, tablas, docs PML derivados del PDF) |
| `shared/templates/change-entry.md` | Plantilla del changelog de **anteproyecto** |
| `shared/templates/cambio-desarrollo.md` | Plantilla del log de **desarrollo** (`Cambios/`) |
| `shared/state/current.yaml` | Fase, blockers, próximos pasos (actualizar si el cierre cambia el estado del proyecto) |

Anteproyecto = producto documental de la tesis.  
Cambios/ = bitácora de ingeniería del sistema ElMisio y del workspace.

---

## 7. Criterio de “listo”

El cierre está **listo** solo si:

1. Hay entrada nueva (o explícitamente justificada como “sin cambios de código/docs”) en el log del autor.
2. README raíz revisado; actualizado si el onboarding cambió.
3. Si aplica: `shared/state/current.yaml` y/o `shared/index.yaml` al día.
4. Ningún secreto (`.env`, keys, tokens) añadido al historial versionable.
5. Si hubo cambio de PDF/anteproyecto: protocolo de `AGENTS.md` + entrada en `anteproyecto/changelog.md`.

---

## 8. Estilo y diseño de la documentación

- Español, tono práctico, comandos reales del repo (no inventar `start.sh` si el archivo es `start-dev.sh`).
- Preferir tablas cortas y checklists a prosa larga.
- En README: nombres de variables, no valores.
- En Cambios: hechos verificables, no opiniones.

---

## Referencias

- README colaboración: `../../README.md`
- Guía Cambios: `../../Cambios/README.md`
- Entrada agentes: `../AGENTS.md`
- Índice: `../index.yaml`
- Estado: `../state/current.yaml`
