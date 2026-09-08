# Prototipo experimental — núcleo modular (S1–S7)

Capa del TFC para **implementar técnicas** y **adoptar bibliotecas** de reducción de contexto sin reescribir ElMisio.

El producto (`POST /answer/` → `process_chain`) **no se modifica**. Este paquete es el grafo de módulos alineado a [`pipeline-rag-tokens.mmd`](../Bibliografia/Anteproyecto/diagramas/pipeline-rag-tokens.mmd).

## Criterio de éxito

Agregar LLMLingua-2 o un compressor de LangChain = un Adapter + `registry.register`. Cero cambios en tokenización, índice, armado del prompt o evaluación.

## Layout

```
prototipo/
  core/           PipelineContext, puertos S1–S7, trials (contratos comparativos)
  generation/     ≤3 técnicas en paralelo vía TechniqueDecorator
  orchestration/  S1 + contextos → 1 llamada API por técnica
  response/       ficha de UI (rating, tokens, ARES/RAGAS pending)
  lab/            Persistencia JSON del laboratorio (corte + export)
  data/           Agente gestor: ledger partido + cache Redis/memoria
  patterns/       Decorator (rerank/compress) + Observer (métricas / data_manager)
  compression/    Catálogo + secuencias YAML + TechniqueDecorator
                  contract.py (lenguaje S5) + modules/<técnica>/ (motor + NOTES)
  adapters/       elmisio, llmlingua, langchain, ragas
  http/           FastAPI de tesis (`app.py`) + contratos /experiment
  web/            Angular (testers)
  deploy/         Docker Compose api + web + redis
  experiments/configs/
  docs/           receta de bibliotecas + mapa familia→puerto
  diagramas/      puertos, patrones y agente gestor (Mermaid)
  tests/
```

## Cómo correr los tests

Desde `d:\Tesis` (PYTHONPATH = raíz del workspace):

```bash
py -3 -m pytest prototipo/tests -q -m "not elmisio_s4"
```

Eso cubre el núcleo Identity (sin Groq, sin FAISS). El pipeline Identity usa `EchoLlmClient`.

### Candado S1–S4 (ElMisio real, local, antes de S5)

Consulta el FAISS/BM25 del producto **sin** `POST /answer/` ni Groq. Hace falta la KB en `ChatBot_ElMisio-GitLab/backend/base_conocimiento_resumido/` y las deps de embeddings del backend (MiniLM).

```bash
py -3 -m pytest prototipo/tests/test_elmisio_s1_s4.py -m elmisio_s4
```

API: `elmisio_s4_manager().run_until_s4({"question": "...", "history": [...]})` → mensaje + historial + chunks. Si cambia la KB, falla el fingerprint: actualizá `prototipo/tests/goldens/kb_fingerprint.txt` y revisá `s4_queries.yaml`.

Al **cerrar** un proceso que tocó `prototipo/`, la skill [cierre-tests-fases](../.cursor/skills/cierre-tests-fases/SKILL.md) obliga a correr **toda** la carpeta `prototipo/tests` (Identity + candado S4 + lo que se sume después). No uses `-m "not elmisio_s4"` en ese cierre.

## Docker (API + Angular)

El producto ElMisio (React + `/answer/`) no se dockeriza acá. El prototipo de tesis sí.

Contrato público (cajas negras): `POST /v1/chat` corre **S1–S4** y **no arma el prompt** (`prompt_built: false`). Inventario de libs: `GET /v1/libraries`. Front: Angular en `web/` (tipos en `web/src/app/api.types.ts`).

Ver [`deploy/README.md`](deploy/README.md). **No construir la imagen** hasta pasar `pytest prototipo/tests`. UI: `http://localhost:4200`.

## S1 — Recibir mensaje del usuario (caja negra)

Contrato estable, independiente del frontend y de la técnica de compresión:

| Dirección | Tipo | Contenido |
|-----------|------|-----------|
| Entrada | `IncomingUserPayload` | texto (+ historial opcional, sesión) |
| Salida | `UserMessage` | mensaje actual + historial |

`Query` queda como alias de `UserMessage`. El `QuerySource` normaliza el texto del turno. El historial lo resuelve `ConversationSource`: Identity usa el payload; ElMisio lee Postgres **solo** si el payload no trae `history` (la suite S4 siempre manda historial para no depender de la DB).

S6 (`PromptBuilder`) concatena el mismo `UserMessage` con distintos `ReducedContext` (truncate, LLMLingua, identity, …). El módulo `compression/` también consume `UserMessage` (vía `as_user_message`). Diagrama: [`diagramas/s1-caja-negra.mmd`](diagramas/s1-caja-negra.mmd).

## Módulo de definición de técnica de compresión

Lee los métodos desde [`compression/catalog/methods.yaml`](compression/catalog/methods.yaml) y ejecuta una **secuencia nombrada** (archivo cuyo nombre coincide con su `name`) como cadena de `TechniqueDecorator`. Cada decorador adapta el mensaje del usuario y los params del paso al contrato de la técnica. Las 11 técnicas del catálogo comprimen con motores **extractivos offline** (sin Docker ni pesos). `backend=library` queda para LLMLingua instalado.

Hay **16 secuencias** en [`compression/sequences/`](compression/sequences/) (C-RT … C-R3LT). Una secuencia es un orden de llamadas, no una clase nueva.

```python
from prototipo.compression import run_compression_sequence

reduced = run_compression_sequence(
    "rerank_then_truncate",
    user_message="¿cuándo son las inscripciones?",
    candidates=[{"id": "1", "text": "chunk..."}],
)
# reduced.method_id == "rerank_then_truncate"
```

El pipeline S1–S6 consume la misma secuencia como reducer (S5), sin que el orquestador conozca las técnicas:

```python
from prototipo.core.registry import get_default_registry

pipeline = get_default_registry().build_pipeline({
    "method_id": "rerank_then_truncate",
    "compression_sequence": "rerank_then_truncate",
})
record = pipeline.run({"question": "¿horario?", "history": []})
```

`TechniqueDecorator` es el único adaptador: arma `chunks` / `params` / `query` y escribe el `ReducedContext`. S6 concatena el `UserMessage` de S1 con ese contexto.

Secuencia de ejemplo: [`compression/sequences/rerank_then_truncate.yaml`](compression/sequences/rerank_then_truncate.yaml) (rerank `top_n=5` → truncate `max_chars=800`). Hace falta PyYAML (`pip install pyyaml`).

## Evaluación comparativa (≤3 técnicas)

```python
from prototipo.response import (
    build_user_facing_response_from_orchestrator,
    apply_user_rating,
    to_display_dict,
)

facing = build_user_facing_response_from_orchestrator(
    {"question": "¿horario?", "history": [{"role": "user", "content": "Hola"}]},
    ["identity", "truncate_chars", "pruning"],
    candidates=[{"id": "1", "text": "Abre de 8 a 14."}],
)
# user_rating es None hasta Likert 1–5
facing = apply_user_rating(facing, "identity", 4)
ui = to_display_dict(facing)  # sin technique_id (evaluación ciega)
```

HTTP de tesis: `POST /experiment/compare` con `{question, techniques, candidates?}`. No se monta en ElMisio.

- Generador: [`generation/README.md`](generation/README.md)
- Orquestador: [`orchestration/README.md`](orchestration/README.md)
- Respuesta UI: [`response/README.md`](response/README.md)

## Agente gestor de datos (S7)

Fuente de verdad: **PostgreSQL** (tablas `lab_*`, esquema en [`data/db/schema.sql`](data/db/schema.sql)). Tests usan SQLite con el mismo ORM. Redis es cache, no almacenamiento.

| Tabla | Contenido |
|-------|-----------|
| `lab_participants` | Testers, ficha, consentimiento |
| `lab_assignments` + methods/gold | Técnicas y gold asignados por cliente |
| `lab_traces` | Cada respuesta (tokens, Likert, elección) |
| `lab_compare_runs` + `lab_compare_arms` | Corrida ciega A/B/C y cada brazo |
| `lab_compare_choices` | Elección del tester |
| `lab_client_quotas` | Cupo de respuestas / gold por cliente |
| `lab_query_index` | Consultas frecuentes |
| `lab_technique_stats` | Asignadas / mostradas / ganadoras |
| `lab_audit_log` | Bitácora insert/update/delete/mutate |

VPS: `TESIS_DATABASE_URL=postgresql://...` y `TESIS_REDIS_URL=redis://...`. Importar un JSON viejo una vez: `TESIS_LAB_IMPORT_JSON=/ruta/lab_state.json`. Admin: `GET /v1/lab/data/tables` y `GET /v1/lab/data/audit`.

## Recetas YAML

- [`experiments/configs/elmisio_baseline.yaml`](experiments/configs/elmisio_baseline.yaml) — truncate 1200 chars (comportamiento actual)
- [`experiments/configs/elmisio_identity.yaml`](experiments/configs/elmisio_identity.yaml) — control \(C_0\)
- [`experiments/configs/rerank_then_llmlingua2.example.yaml`](experiments/configs/rerank_then_llmlingua2.example.yaml) — ejemplo C7

## Facade ElMisio (C6, todavía no enganchada)

```python
from prototipo.adapters.elmisio.facade import process_chain_via_pipeline
# Futuro, una línea en App/routers/chatbot.py — hoy process_chain sigue igual.
```

## Docs

- [**Glosario canónico de métricas**](evaluation/METRICAS.md) — concepto, fórmula y homónimos (`tokens_out`, validez ≠ Likert, costo USD ≠ `reduce_ms`)
- [Receta de adopción de biblioteca](docs/receta-adopcion-biblioteca.md)
- [Familias S5 → puerto](docs/familias-s5-a-puertos.md)
- [S1 caja negra](diagramas/s1-caja-negra.mmd)
- [Agente gestor de datos](diagramas/data-gestor.mmd)
