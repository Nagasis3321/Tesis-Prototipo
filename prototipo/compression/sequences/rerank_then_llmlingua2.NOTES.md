# NOTES — secuencia `rerank_then_llmlingua2` (C-RL)

Combinación S5 **Rerank then LLMLingua-2**. Id YAML: `rerank_then_llmlingua2`.

Docs de tesis: `Bibliografia/.../02-C-RL_rerank-llmlingua2/flujo-y-logica.md`.

## Flujo teórico (checklist)

1. Entrada: mismos chunks S4 + query.
2. **Rerank CrossEncoder**: score(query, chunk); reordenar; `top_n=7` (default). Texto de sobrevivientes **intacto**.
3. Concatenar sobrevivientes (lo hace el decorator / siguiente paso al leer `origin_text`).
4. **LLMLingua-2** a `target_tokens=400` (compresión dura extractiva).
5. Salida texto extractivo para S6.

## YAML actual

```yaml
steps:
  - method: rerank
    params: { top_n: 7, backend: library }
  - method: llmlingua2
    params: { target_tokens: 400, backend: auto }
```

- **rerank `library`**: camino paper (CrossEncoder). Sin `sentence-transformers`/pesos → offline + warning (CI-safe).
- **llmlingua2 `auto`**: “library si disponible” — PromptCompressor si hay paquete `llmlingua`; si no, offline (CI-safe). Forzar paper: `backend: library` con lib instalada.

## Cómo llamar

```python
from prototipo.compression import run_compression_sequence

reduced = run_compression_sequence(
    "rerank_then_llmlingua2",
    user_message="¿horario de inscripción del DNI en RENAPER?",
    candidates=[{"id": "dni", "text": "..."}, {"id": "tax", "text": "..."}],
)
# reduced.method_id == "rerank_then_llmlingua2"
```

Compare: incluir `"rerank_then_llmlingua2"` en la lista de técnicas junto a `identity` / `truncate_chars`.

## Ownership

- Este YAML + `modules/rerank/` = C-RL.
- `modules/llmlingua2/` = otro agente; solo se consume vía catálogo.
