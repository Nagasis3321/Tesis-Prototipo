---
name: cierre-tests-fases
description: >-
  Al cerrar un proceso del prototipo S1–S7, ejecuta TODOS los tests acumulados
  (viejos y nuevos) de las fases implementadas hasta el momento. Use when
  finishing work, closing a session, after implementing a phase, adding tests,
  or the user asks to run the thesis test suite, candado S1–S4, pytest prototipo,
  or to close/verificar el trabajo.
---

# Cierre: tests de todas las fases hasta ahora

Leé este archivo y [suite.md](suite.md) **antes** de dar por cerrado un proceso que tocó `prototipo/` (código, tests, catálogo, adapters ElMisio).

El trabajo **no está cerrado** hasta que la suite acumulada corrió en esta sesión y reportaste el resultado.

No aplica a oleadas que **solo** tocaron LaTeX del anteproyecto (eso es `latex-marcado-cambios`).

## Rol

Sos el candado de regresión del TFC. No elijas un subconjunto “de lo que toqué”. Corrés **viejos y nuevos**: Identity, S1, orquestador, compare, **y** el candado ElMisio S1–S4 (`elmisio_s4`). Cuando exista S5+, esos tests entran solos si viven en `prototipo/tests/`.

## Cómo ejecutar (obligatorio)

Desde la raíz del workspace (`d:\Tesis` o el equivalente):

```bash
py -3 -m pytest prototipo/tests -q --tb=short
```

Equivalente (mismo conjunto): [scripts/run_suite.py](scripts/run_suite.py)

```bash
py -3 .cursor/skills/cierre-tests-fases/scripts/run_suite.py
```

- **Un** comando, **toda** la carpeta `prototipo/tests`. Sin `-k` que recorte. Sin `-m "not elmisio_s4"`.
- `PYTHONPATH` = raíz del workspace (el `conftest` ya la inserta; `run_suite.py` también).
- Si `py -3` no existe, usá `python` / `python3` del venv de ElMisio (`ChatBot_ElMisio-GitLab/backend/Dependencies`) **si ese venv apunta a esta máquina**.

## Qué reportar en el chat

1. Comando corrido y cwd.
2. Passed / failed / errors / deselected (debe ser **0 deselected** si corriste sin `-m`).
3. Si falló `elmisio_s4`: decir si es regresión de retrieval o entorno (venv ajeno, sin MiniLM, KB ausente, fingerprint). Mensaje de fingerprint: actualizar `prototipo/tests/goldens/kb_fingerprint.txt` y revisar `s4_queries.yaml`.
4. No marques el proceso listo si falló un test de fase ya implementada.

## Al agregar tests de una fase nueva

1. Poné los archivos en `prototipo/tests/` (`test_*.py`). Pytest los recoge **sin** editar esta skill.
2. Si hace falta un marker, agregalo en `prototipo/pyproject.toml` **y** una fila en [suite.md](suite.md).
3. No borres ni saltees tests de fases anteriores.
4. No pegues a `POST /answer/` ni a Groq en el candado de fases previas a S6.

## Inventario vivo

La lista de fases y markers está en [suite.md](suite.md). Actualizala cuando implementes S5+; el comando de cierre sigue siendo el mismo (`prototipo/tests` entero).
