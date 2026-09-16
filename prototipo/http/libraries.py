"""Inventario de bibliotecas del prototipo de tesis.

Fuente de verdad para GET /v1/libraries. Distingue S1–S4 en el chat,
S5 en el catálogo de reducción, S6 opt-in de generación y S7 (lab + RAGAS).
El frontend no importa este módulo: lo consume por HTTP.
"""

from __future__ import annotations

from typing import Any


def libraries_inventory() -> dict[str, Any]:
    return {
        "api_version": "v1",
        "scope": "prototipo-tesis",
        "note": (
            "La imagen Docker instala las bibliotecas de S1–S7. S1–S4 corren en el "
            "chat; S5 comprime con motores extractivos offline en el catálogo. "
            "Los pesos de papers (LLMLingua, CrossEncoder, SmolLM) siguen opcionales."
        ),
        "phases": [
            {
                "id": "S1",
                "name": "Mensaje del usuario",
                "status": "en_contenedor",
                "used_now": [
                    {
                        "name": "pydantic",
                        "pip": "pydantic",
                        "why": "DTO de entrada (IncomingUserPayload) y contrato HTTP",
                    },
                    {
                        "name": "FastAPI",
                        "pip": "fastapi",
                        "why": "Transporte HTTP. El núcleo S1 no importa FastAPI",
                    },
                ],
                "planned": [],
            },
            {
                "id": "S2",
                "name": "Conteo de tokens",
                "status": "en_contenedor",
                "used_now": [
                    {
                        "name": "ApproxTokenCounter",
                        "pip": None,
                        "why": "Aprox. ~4 chars/token, sin dependencia extra",
                    },
                ],
                "planned": [
                    {
                        "name": "tiktoken",
                        "pip": "tiktoken",
                        "in_image": True,
                        "why": "Tokenizer alineado a modelos OpenAI (instalado; aún no sustituye ApproxTokenCounter)",
                    },
                    {
                        "name": "tokenizers / transformers",
                        "pip": "tokenizers",
                        "in_image": True,
                        "why": "Tokenizer del LLM target (Groq/HF)",
                    },
                ],
            },
            {
                "id": "S3",
                "name": "Indexación (offline; el chat reutiliza el índice)",
                "status": "en_contenedor",
                "used_now": [
                    {
                        "name": "sentence-transformers",
                        "pip": "sentence-transformers",
                        "why": "Embeddings MiniLM (all-MiniLM-L6-v2)",
                    },
                    {
                        "name": "langchain-huggingface",
                        "pip": "langchain-huggingface",
                        "why": "Puente embeddings HF usado por ElMisio",
                    },
                    {
                        "name": "faiss-cpu",
                        "pip": "faiss-cpu",
                        "why": "Índice vectorial persistido",
                    },
                    {
                        "name": "rank-bm25",
                        "pip": "rank-bm25",
                        "why": "Pata léxica del retriever híbrido",
                    },
                    {
                        "name": "PyPDF2",
                        "pip": "pypdf2",
                        "why": "Extracción del dataset de trámites (offline)",
                    },
                    {
                        "name": "langchain / langchain-community",
                        "pip": "langchain-community",
                        "why": "Documentos y FAISS wrapper del producto",
                    },
                    {
                        "name": "numpy / torch / transformers",
                        "pip": "torch",
                        "why": "Runtime de MiniLM (no se llama al LLM de chat)",
                    },
                ],
                "planned": [
                    {
                        "name": "RAPTOR / late chunking",
                        "pip": None,
                        "why": "Otras estrategias de Chunker; mismo puerto S3",
                    },
                ],
            },
            {
                "id": "S4",
                "name": "Recuperación de documentos",
                "status": "en_contenedor",
                "used_now": [
                    {
                        "name": "ElMisioHybridRetriever",
                        "pip": None,
                        "why": "FAISS + BM25 + soft routing, sin Groq",
                    },
                ],
                "planned": [
                    {
                        "name": "Adaptive-RAG / Self-RAG",
                        "pip": None,
                        "why": "Puerto RetrievalRouter (none/once/iterative)",
                    },
                ],
            },
            {
                "id": "S5",
                "name": "Reducción de tokens / contexto",
                "status": "bibliotecas_en_imagen",
                "used_now": [
                    {
                        "name": "identity",
                        "pip": None,
                        "why": "Control C0; no comprime",
                    },
                    {
                        "name": "truncate_chars",
                        "pip": None,
                        "why": "Truncado global por caracteres (baseline ElMisio)",
                    },
                    {
                        "name": "rerank / pruning / recomp / exit / cpc",
                        "pip": None,
                        "why": "Motores extractivos offline en compression/techniques/",
                    },
                    {
                        "name": "llmlingua2 / longllmlingua / compact",
                        "pip": None,
                        "why": "Aprox. offline; backend=library cuando la lib esté instalada",
                    },
                ],
                "planned": [
                    {
                        "name": "llmlingua",
                        "pip": "llmlingua",
                        "in_image": True,
                        "why": "LLMLingua-2 y LongLLMLingua (lib opcional; el catálogo usa offline)",
                    },
                    {
                        "name": "sentence-transformers CrossEncoder",
                        "pip": "sentence-transformers",
                        "in_image": True,
                        "why": "Re-ranking (nodo RR); Decorator de Retriever",
                    },
                    {
                        "name": "LangChain BaseDocumentCompressor",
                        "pip": "langchain",
                        "in_image": True,
                        "why": "Extractores/compressors plug-in en puerto ContextReducer",
                    },
                    {
                        "name": "transformers (encoder extractivo)",
                        "pip": "transformers",
                        "in_image": True,
                        "why": "RECOMP extractivo; no BART abstractivo por defecto",
                    },
                    {
                        "name": "SmolLM2 local (CompAct)",
                        "pip": "transformers",
                        "in_image": True,
                        "why": "transformers en imagen; pesos SmolLM2 se bajan al usar CompAct, no en el build",
                    },
                    {
                        "name": "EXIT / CPC / Selective Context",
                        "pip": None,
                        "why": "Pruning keep/drop; adapters propios sobre ContextReducer",
                    },
                ],
            },
            {
                "id": "S6",
                "name": "Armado de prompt y LLM",
                "status": "bibliotecas_en_imagen",
                "used_now": [
                    {
                        "name": "Anthropic Claude",
                        "pip": "anthropic",
                        "in_image": True,
                        "why": "S6: compare y generate=true leen ANTHROPIC_API_KEY de prototipo/.env",
                    },
                    {
                        "name": "EchoLlmClient",
                        "pip": None,
                        "why": "Fallback de tests y si no hay clave; no es el camino del laboratorio",
                    },
                ],
                "planned": [
                    {
                        "name": "groq / langchain-groq",
                        "pip": "langchain-groq",
                        "in_image": True,
                        "why": "LLM de ElMisio (POST /answer/); no es el chat del prototipo",
                    },
                    {
                        "name": "openai",
                        "pip": "openai",
                        "in_image": True,
                        "why": "API alternativa según anteproyecto (instalada; no cableada al chat)",
                    },
                ],
            },
            {
                "id": "S7",
                "name": "Evaluación",
                "status": "bibliotecas_en_imagen",
                "used_now": [
                    {
                        "name": "MetricsObserver",
                        "pip": None,
                        "why": "Tokens/latencia en extras; RAGAS va por RagasObserver",
                    },
                    {
                        "name": "DataManagerAgent",
                        "pip": None,
                        "why": "Gestor S7: ledger partido (compare, cupos, técnicas, frecuentes) + cache caliente",
                    },
                    {
                        "name": "PostgreSQL",
                        "pip": "psycopg2-binary",
                        "in_image": True,
                        "why": "Fuente de verdad del lab: testers, compare, cupos, auditoría (VPS)",
                    },
                    {
                        "name": "SQLAlchemy",
                        "pip": "sqlalchemy",
                        "in_image": True,
                        "why": "ORM de las tablas lab_* del agente gestor",
                    },
                    {
                        "name": "redis",
                        "pip": "redis",
                        "in_image": True,
                        "why": "Cache caliente de stats y respuestas repetidas (no es la fuente de verdad)",
                    },
                ],
                "planned": [
                    {
                        "name": "ragas",
                        "pip": "ragas",
                        "in_image": True,
                        "why": "Métricas reference-free; RagasObserver persiste en lab_ragas_scores",
                    },
                    {
                        "name": "pandas",
                        "pip": "pandas",
                        "in_image": True,
                        "why": "Tablas de resultados",
                    },
                    {
                        "name": "matplotlib",
                        "pip": "matplotlib",
                        "in_image": True,
                        "why": "Gráficos de overhead y ΔC",
                    },
                    {
                        "name": "bert-score",
                        "pip": "bert-score",
                        "in_image": True,
                        "why": "Métrica léxica/semántica auxiliar de S7",
                    },
                ],
            },
        ],
        "frontend": {
            "status": "en_contenedor",
            "used_now": [
                {
                    "name": "Angular",
                    "pip": None,
                    "npm": "@angular/core",
                    "why": "UI testers; caja negra respecto del pipeline",
                },
                {
                    "name": "RxJS",
                    "npm": "rxjs",
                    "why": "HTTP asíncrono",
                },
                {
                    "name": "nginx",
                    "why": "Sirve el estático y proxea /api → backend",
                },
            ],
            "not_in_this_stack": [
                "React de ElMisio (producto; POST /answer/ intacto)",
            ],
        },
        "runtime": {
            "api_image": "python:3.11-slim",
            "web_image": "node:22-alpine → nginx:1.27-alpine",
            "probe": "/v1/runtime",
            "requirements": [
                "ChatBot_ElMisio-GitLab/backend/Requirements.txt",
                "prototipo/deploy/requirements-s-phases.txt",
            ],
        },
    }


def planned_pip_packages() -> list[str]:
    """Nombres pip previstos (S2 tokenizer, S5, S6, S7). Útil para tests."""
    names: list[str] = []
    for phase in libraries_inventory()["phases"]:
        for item in phase["planned"]:
            pip = item.get("pip")
            if pip:
                names.append(pip)
    return sorted(set(names))
