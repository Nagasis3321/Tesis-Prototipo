# Técnica: truncado por caracteres (baseline ElMisio)

Se usa en: C-RT, C-PT, C-LT, C-ST, C-R3T, C-RPT, C-RLT, C-RST, C-R3LT. El producto hoy trunca el prompt a **1 200 caracteres**.

## Al nivel más simple

Es una tijera. Cuenta letras desde el **inicio** del texto concatenado y corta cuando llega a `max_chars`. No lee la pregunta. No sabe qué es una fecha. Si el horario del trámite está en la última línea del fragmento, esa línea desaparece.

Por eso es el **baseline de producto**, no una técnica de paper: barato, predecible, ciego.

## Qué entra y qué sale

- Entra: chunks (se concatenan en el orden que tengan).
- Sale: un texto (o chunks recortados) que no supera `max_chars`.
- `requires_query`: **no**.

1 200 caracteres en español ≈ **250–350 tokens** (unas 4 letras por token BPE). En las tablas usamos ~300 tokens.

La secuencia de ejemplo del prototipo usa `max_chars: 800` (~200 tokens) después del rerank.

## Cómo lo hace (lógica)

```
texto = chunk1 + chunk2 + ...
si largo(texto) > max_chars:
    texto = texto[0 : max_chars]
```

No hay modelo. Cabe en diez líneas. El motor `truncate_chars` aplica este corte sobre el concatenado (`\n\n` entre chunks), default 1 200. Es el primer shared del prototipo ([ideas de implementación](../../tecnicas-y-combinaciones/ideas-implementacion.md)).

## Resultados que da

| Ventaja | Costo de calidad |
|---------|------------------|
| Ratio enorme vs 4 800 tok (~16×) | Pierde cola: anexos, excepciones, “salvo que…” |
| ~1 ms, cero GPU | Si el rerank no corrió antes, el “inicio” puede ser un PDF ajeno |
| Groq responde rápido porque el prompt es corto | No es inteligencia; es presupuesto |

## Costo

- Implementación: **baja**. Una función. Sin pip extra.
- Procesamiento: despreciable frente a Groq.
- Shared: un `TruncateTechnique` con `max_chars` parametrizable. C-RT usa 800, el producto 1200, C-R3LT 800: **mismo código**.

## En el prototipo

Id: `truncate_chars`. Default `max_chars=1200`, `cut=char`. Motor en `modules/truncate`. Las combinaciones que lo nombran en YAML heredan el corte.
