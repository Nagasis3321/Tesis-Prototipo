# Generador de contextos comprimidos

Arma hasta **3 contextos etiquetados** a partir del mismo mensaje de usuario y
los mismos candidatos. Cada técnica corre en paralelo; el llamado a una técnica
del catálogo pasa siempre por `TechniqueDecorator` (nunca `technique.compress`
a mano). Las técnicas del catálogo comprimen de verdad con motores extractivos
offline (sin Docker). `backend=library` queda reservado para libs opcionales.

## Firma pública

```python
from prototipo.generation import generate_labeled_contexts

bundle = generate_labeled_contexts(
    user_message,   # UserMessage | str | dict de frontend
    techniques,     # list[str | dict | TechniqueRequest], largo 1..3
    candidates=None,
    *,
    catalog=None,
    max_workers: int = 3,
)  # -> LabeledContextBundle
```

## Contrato I/O

| Dirección | Tipo | Contenido |
|-----------|------|-----------|
| Entrada | `user_message` | `UserMessage`, `str` o dict (`question` / `text` / `message` + `history` opcional). Se normaliza con `as_user_message` (S1). |
| Entrada | `techniques` | 1 a 3 ids de catálogo (`identity`, `truncate_chars`, `pruning`, …) o secuencias nombradas (`rerank_then_truncate`). También dicts o `TechniqueRequest`. |
| Entrada | `candidates` | `CandidateSet`, lista de `str` / `dict` / `Chunk`, o `None`. Se normaliza con `as_candidates`. |
| Salida | `LabeledContextBundle` | `user_message`, `candidates` y `contexts` (lista de `LabeledContext` ordenada por `order`). |

Cada `LabeledContext` trae:

- `technique_id` — id pedido (método o secuencia)
- `order` — orden de presentación, no de dependencia
- `reduced` — `ReducedContext` (`method_id` coherente con `technique_id`)
- `user_message` — el mismo mensaje normalizado

`bundle.by_technique()` indexa por `technique_id`.

## Resolución de cada técnica

1. Si `technique_id` está en `MethodCatalog.known()`: `catalog.build(id)` + `TechniqueDecorator(identity_chain, technique, params)` sobre un `CompressionState` propio (copia de chunks).
2. Si no: secuencia nombrada vía `run_compression_sequence` (p. ej. `rerank_then_truncate`).
3. Si no es método ni secuencia: `UnknownMethodError` o `UnknownSequenceError`.

0 técnicas → `EmptyTechniquesError`. Más de 3 → `TooManyTechniquesError`.
Si un hilo falla, se relanza la excepción original (no se devuelve un bundle a medias).

## Ejemplo

```python
from prototipo.generation import generate_labeled_contexts

bundle = generate_labeled_contexts(
    {"question": "¿horario de inscripción?", "history": [{"role": "user", "content": "Hola"}]},
    ["identity", "truncate_chars", "rerank_then_truncate"],
    candidates=[{"id": "1", "text": "Las inscripciones abren en marzo."}],
)
# bundle.by_technique()["identity"].reduced.method_id == "identity"
# bundle.user_message.text == "¿horario de inscripción?"
```

Los DTOs viven en `prototipo.core.trials` (`TechniqueRequest`, `LabeledContext`,
`LabeledContextBundle`). Este módulo no los redefine.
