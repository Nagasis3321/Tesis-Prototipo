# Inventario de la suite acumulada

Actualizar este archivo al sumar una fase. El comando de cierre **no cambia**: `py -3 -m pytest prototipo/tests`.

Hasta ahora (S1–S4 + núcleo Identity; S5 motores offline; S6 Claude opt-in; S7 data-gestor):

| Fase | Qué cubre | Archivos / marker | Extra |
|------|-----------|-------------------|--------|
| Núcleo Identity | Pipeline S1–S6 echo, registry, observers, compare, HTTP tesis, sequences | `test_pipeline_identity.py`, `test_s1_user_message.py`, `test_registry.py`, `test_observers.py`, `test_embeddings_port.py`, `test_decorator_reducer.py`, `test_compression_module.py`, `test_compare_flow.py`, `test_api_orchestrator.py`, `test_user_response.py`, `test_context_generator.py`, `test_integration_s1_compression.py` | Sin Groq, sin FAISS |
| S1–S4 Identity | `run_until_s4`, ConversationSource | `test_turn_s1_s4.py` | Sin ElMisio |
| S1–S4 ElMisio | Retrieve real FAISS/BM25, goldens de trámites, fingerprint KB | `test_elmisio_s1_s4.py` marker `elmisio_s4` | KB en `ChatBot_ElMisio-GitLab/backend/base_conocimiento_resumido/`; MiniLM; goldens en `prototipo/tests/goldens/` |
| HTTP tesis v1 | Contrato `/v1/chat` S1–S4+S5; `/v1/catalog`; `/v1/prompts` (temas + modelos paso 3); `/v1/compare` ≤3; filtro local `simple`/`context`; `/v1/libraries`; `/v1/runtime`; `/v1/knowledge` | `test_http_app.py`, `test_http_compare.py`, `test_message_filter.py`, `test_libraries_inventory.py`, `test_runtime_probe.py`, `test_knowledge_elmisio.py`, `test_prompts_catalog.py` | KB `base_conocimiento_resumido` embebida en imagen API |
| S5 | 11 técnicas + contrato `s5_*` + 18 YAML + utilidades offline | `test_s5_*.py`, `test_offline_text.py`, `test_offline_units.py` | Offline; cada módulo en `compression/modules/<id>/` con NOTES.md; LongLLMLingua compone rerank+llmlingua2 |
| Campaña S5 | Test masivo 30×políticas, métricas, ranking de 6; retrieve léxico KB; ficha tiempo/costo; glosario canónico | `test_campaign_s5.py`, `test_kb_lexical.py`, `test_technique_eval.py`, `test_metric_glossary.py` | Offline; el test usa `--seed-only` vía `run(limit=2)`; KB PDFs para `test_kb_lexical`; `METRICAS.md` es la fuente de significado |
| S6 Claude | Secreto `prototipo/.env`; compare/generate usan Claude fuera de pytest | `test_secrets.py`, `test_claude_client.py` | Tests con Echo; no pegan a Anthropic |
| Prompt compare | Plantilla ElMisio + bandas 50–180 + filtro de trámite + extractive | `test_compare_prompt.py`, `test_tramite_focus.py` | Sin Anthropic; packing + foco de chunks |
| S7 data-gestor | PostgreSQL/SQLite tablas lab_*, auditoría, cache Redis, HTTP `/v1/lab/data` | `test_data_agent.py`, `test_lab_db.py` | Tests en SQLite; VPS en Postgres |
| Admin vistas + Redis punteros | JSON materializado en disco; Redis solo path/sha; `/v1/lab/stats` sin bundle; `/v1/lab/admin/views` | `test_admin_views.py` | Volumen `TESIS_ADMIN_VIEWS_DIR`; lab = KVM8 |
| S5 métricas lab | Persistencia reduce_ms/tokens/costo, endpoints `/v1/lab/metrics`, bitácora IP/actor, bloqueo IP | `test_lab_http.py`, `test_lab_db.py` | Admin 05 + participante paso 5 |
| Análisis no humano (RAGAS) | Motor S7 + tabla `lab_ragas_scores` (DB canónica), agregados SQL, endpoints `/v1/lab/metrics/non-human`, barrido periódico de huecos | `test_non_human_ragas.py`, `test_ragas_sweeper.py` | Engine `PROTOTIPO_RAGAS_ENGINE`; JSONL solo si `PROTOTIPO_NON_HUMAN_JSONL=1`; sweeper cada 5–8 min |
| Ensayo de campo 500×10 | 500 testers × 10 respuestas, firmas por técnica, reopen SQLite, HTTP, exclusión, IDs únicos | `test_lab_metrics_load.py` | Sin LLM; SQLite archivo |

Markers en `prototipo/pyproject.toml`:

- `elmisio_s4`: retrieval real ElMisio hasta S4
