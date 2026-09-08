# truncate_chars — tijera ciega (baseline de producto)

Motor: `engine.py`. Fachada: `techniques/truncate.py`. Contrato: `contract.py` + `LENGUAJE.md`.

## Qué ES

Una tijera. Cuenta caracteres desde el **inicio** del concatenado (`chunk1 + "\n\n" + chunk2 + …`) y corta al llegar a `max_chars`. Default **1200** (ElMisio hoy). No lee la pregunta (`requires_query=false`). No puntúa oraciones. No comprime tokens. Familia `truncate`, unidad `chunk`, extractivo, backend offline.

Es el **baseline de producto**, no un paper. Barato, predecible, ciego. Complejidad **O(n)** sobre el texto, **cero GPU**, sin `pip` extra.

`cut=char` es el único modo activo. `cut=word` está declarado para un recorte futuro a frontera de palabra; **no** se activa por defecto (si llega otro valor, warning y se usa `char`).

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

## Riesgo ElMisio

El dato útil de un trámite (horario, excepción, “salvo que…”, anexo) suele estar **al final** del PDF o del chunk. La tijera lo pierde. Warning si el corte cae a mitad de un chunk (`truncated=true` en metadata). Si no queda ni el separador, se omiten los chunks siguientes.

No es un fallo de implementación: es el costo de calidad del baseline. Las combinaciones C-RT, C-PT, C-LT, … existen para mitigarlo (ordenar o podar *antes* de cortar).
