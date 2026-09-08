# Combinaciones técnicas — reducción de tokens

Reconstrucción de la comparación S5 para el TFC ElMisio (Isaac Terleski y Mauricio Velázquez).

**Hipótesis, no resultados.** Los stubs del prototipo todavía no comprimen.

## Estructura pedida

| # | Qué | Path |
|---|-----|------|
| 1 | Archivo general: las 16 combinaciones con título, motivo, flujo (texto + mermaid) y tabla de costos | [`00-general-combinaciones.md`](00-general-combinaciones.md) |
| 2 | Una carpeta por combinación, con explicación extensa y flujo de pasos | `01-C-RT_…` … `16-C-R3LT_…` → `flujo-y-logica.md` |
| 3 | Apartado shared: técnicas y pipeline que se programan **una vez** | [`00-shared/`](00-shared/README.md) |

Mapa previo (8 recetas cableadas, no se borra): [`../tecnicas-y-combinaciones/`](../tecnicas-y-combinaciones/).

Regenerar índice y carpetas: `py -3 _gen_estructura.py`.
