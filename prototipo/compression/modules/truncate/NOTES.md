# truncate_chars — tijera ciega (baseline de producto)

Motor: `engine.py`. Fachada: `techniques/truncate.py`. Contrato: `contract.py` + `LENGUAJE.md`.

## Qué ES

Una tijera. Cuenta caracteres desde el **inicio** del concatenado
(`chunk1 + "\n\n" + chunk2 + …`) y corta al llegar a `max_chars`. Default
**1200** (ElMisio hoy). No lee la pregunta (`requires_query=false`). No
puntúa oraciones. No comprime tokens. Familia `truncate`, unidad `chunk`,
extractivo, backend offline.

Es el **baseline de producto**, no un paper. Barato, predecible, ciego.
Complejidad **O(n)** sobre el texto, **cero GPU**, sin `pip` extra.

`cut=char` es el único modo activo. `cut=word` está declarado para un
recorte futuro a frontera de palabra; **no** se activa (si llega otro
valor, warning y se usa `char`). Params desconocidos → warning e ignore.

## Proceso (pasos 1–6, alineados al motor)

1. Leer `max_chars` (default 1200) y `cut`.
2. Concatenar chunks en orden con delimitador `\n\n`.
3. Si `len(concat) <= max_chars` → clones intactos.
4. Si excede: chunks enteros que caben; corte intra-chunk al límite; descartar cola.
5. No usar la query. No puntuar relevancia.
6. Warnings claros si `cut≠char` u otros params inválidos.

Metadata `s5_*`: `family=truncate`, `unit=chunk`, `extractive=true`,
`method=truncate_chars`, `backend=offline`. Extra de corte:
`truncated=true` en el chunk partido.

## Qué NO ES

| Técnica | Por qué no es esto |
|---------|-------------------|
| **pruning** | El pruning elige oraciones con solapamiento a la query. Truncate no mira la query ni oraciones. |
| **LLMLingua / LLMLingua-2** | Esos recortan *tokens* con un modelo (o stub token-level). Truncate recorta *caracteres* del string. |
| **RECOMP / summarization** | Resumen extractivo query-aware a presupuesto de tokens. Truncate no resume: tira la cola. |
| **rerank** | El rerank reordena (y a veces descarta) chunks. Truncate no reordena: el “inicio” es el orden que le den. |

Por eso existe **rerank-then-truncate** (C-RT): el rerank pone el trámite útil adelante; la tijera aplica el presupuesto de producto. Sin ese orden, el “inicio” puede ser un PDF ajeno.

## Relación ~4 chars/token (S2)

`ApproxTokenCounter` / `count_tokens` ≈ `len(text) // 4`. 1 200 caracteres en español ≈ **250–350 tokens** (en tablas usamos ~300). C-RT usa `max_chars: 800` (~200 tokens) **después** del rerank: mismo motor, otro número.

Extras del motor: `max_chars`, `tokens_in`, `tokens_out`, `cut`. No se muta la lista de entrada: cada chunk de salida es un `clone_chunk`.

## Cómo llamar

```python
from prototipo.compression.catalog import MethodCatalog

tech = MethodCatalog.from_file().build("truncate_chars")
out = tech.compress(chunks, {"max_chars": 1200, "cut": "char"}, query=None)
# o vía motor directo:
from prototipo.compression.modules.truncate.engine import TruncateEngine
from prototipo.compression.contract import TechniqueInput
out = TruncateEngine().apply(
    TechniqueInput.from_call("truncate_chars", chunks, {"max_chars": 800}, None)
)
```

## Riesgo ElMisio

El dato útil de un trámite (horario, excepción, “salvo que…”, anexo) suele estar **al final** del PDF o del chunk. La tijera lo pierde. Warning si el corte cae a mitad de un chunk (`truncated=true` en metadata). Si no queda ni el separador, se omiten los chunks siguientes.

No es un fallo de implementación: es el costo de calidad del baseline. Las combinaciones C-RT, C-PT, C-LT, … existen para mitigarlo (ordenar o podar *antes* de cortar).
