# Cambios/ — Log de desarrollo (auditoría)

Bitácora **append-only** del trabajo diario sobre ElMisio y la tesis. Sirve para que Isaac, Mauricio y los agentes sepan qué se hizo, por qué y cómo verificarlo.

## Quién escribe dónde

| Autor | Archivo |
|-------|---------|
| Isaac Lorenzo Terleski | `Isaac_Terleski.md` |
| Daniel Mauricio Velázquez | `Mauricio_Velazquez.md` |

Si un agente no sabe el autor: **preguntar** antes de escribir. No inventar autoría.

## Cuándo registrar

- Fin de sesión de agente que modificó el repo
- Fin de jornada humana con cambios relevantes
- Antes de PR / push
- Cambio de fase o hito

## Formato de entrada

Usar [`_plantilla-entrada.md`](_plantilla-entrada.md). Ejemplo:

```markdown
## 2026-08-12 — título corto
- Autor: Isaac | Mauricio
- Ámbito: front | back | shared | docs | docker | experimento
- Qué se hizo:
- Por qué:
- Archivos tocados:
- Cómo verificar:
- Estado: hecho | en_progreso | bloqueado
```

## Reglas

1. **Append-only:** agregar al final (o debajo del encabezado del archivo). No reescribir ni borrar entradas viejas.
2. Una entrada = un bloque de trabajo coherente (no un commit por línea innecesaria).
3. Paths concretos en “Archivos tocados”.
4. “Cómo verificar” debe ser ejecutable (comando, URL, test manual).

## Distinción importante

| Log | Para qué |
|-----|----------|
| `Cambios/*.md` (esta carpeta) | Desarrollo diario: código, Docker, docs de colaboración, experimentos |
| `shared/anteproyecto/changelog.md` | Cambios del **recurso Anteproyecto** (PDF/meta/tablas PML) |

No mezclar: un fix de FastAPI va a `Cambios/`; un resync del PDF va al changelog del anteproyecto.

## Proceso normativo

Ver `shared/processes/final-readme-cambios.md` y `shared/AGENTS.md`.
