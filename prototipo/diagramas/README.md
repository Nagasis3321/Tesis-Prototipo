# Diagramas del núcleo modular

- `puertos-s1-s7.mmd` / `.svg` — puertos de software (S1–S7 + Gate)
- `s1-caja-negra.mmd` — S1: payload genérico → UserMessage → concat con contextos
- `patrones-adopcion.mmd` / `.svg` — Adapter, Strategy, Decorator, Registry, Observer
- `technique-decorator.mmd` — `TechniqueDecorator`: llamado y paso de variables entre el módulo de definición y las técnicas

- `contrato-frontend-backend.mmd` — Angular ↔ `/v1/chat` (S1–S4, sin prompt)
- `data-gestor.mmd` — agente gestor: ledger partido + cache Redis/memoria

Marco teórico (mismas etapas, citas): [`../../Bibliografia/Anteproyecto/diagramas/pipeline-rag-tokens.mmd`](../../Bibliografia/Anteproyecto/diagramas/pipeline-rag-tokens.mmd)

Mapeo teoría → puertos: [`../../Bibliografia/Anteproyecto/diagramas/pipeline-puertos-software.mmd`](../../Bibliografia/Anteproyecto/diagramas/pipeline-puertos-software.mmd)
