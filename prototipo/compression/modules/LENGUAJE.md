# Lenguaje compartido S5 (TFC ElMisio)

Una técnica **no** es un programa. Es un `CompressionEngine` que traduce
`TechniqueInput` → `TechniqueOutput`. El decorator, las secuencias YAML y el
compare no cambian.

## Contrato (obligatorio)

| Pieza | Dónde | Qué es |
|-------|--------|--------|
| Tipos de dominio | `core.context.Chunk`, `UserMessage` | Lo único que cruza S4/S5/S6 |
| Puerto público | `TechniqueModule.compress(chunks, params, query)` | Lo llama `TechniqueDecorator` |
| Puerto interno | `CompressionEngine.apply(TechniqueInput)` | Lo implementa cada carpeta de `modules/` |
| Resultado | `TechniqueOutput(chunks, warnings, extras)` | Warnings al estado; extras + metadata `s5_*` |

## Vocabulario de extras / metadata

No inventar claves. Usar:

- `s5_family`: `control` \| `truncate` \| `rerank` \| `prune` \| `summarize` \| `prompt` \| `compact`
- `s5_unit`: `chunk` \| `sentence` \| `token`
- `s5_extractive`: bool (trámites: preferir `true`)
- `s5_backend`: `offline` \| `library`
- `s5_method`: id del catálogo

Oraciones: `offline.units.SentenceUnit` (pruning, RECOMP, EXIT, CPC, CompAct).
Tokens aproximados: `offline.text.count_tokens` (~4 chars, mismo que S2).

`summarization` (abstractivo DistilBART / proxy offline) ≠ `recomp`
(extractivo). Misma familia `summarize`, motores distintos.

## Qué no se toca al profundizar una técnica

`decorator.py`, `runner.py`, `sequence.py`, `core/`, `POST /answer/`, Docker.
Una combinación nueva = YAML, no una clase nueva.
