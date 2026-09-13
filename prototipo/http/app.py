"""App FastAPI del prototipo de tesis. No es el FastAPI de ElMisio.

Contrato público (caja negra): /v1/*. El frontend Angular solo habla con eso.
S1–S4 corren siempre; el prompt (S6) no se arma salvo generate=true.
"""

from __future__ import annotations

from prototipo.http.catalog import catalog_payload
from prototipo.evaluation.prompts_catalog import prompts_catalog
from prototipo.http.chat import handle_chat, phase_catalog, store_rating
from prototipo.http.compare import handle_compare, handle_compare_choice, handle_compare_ragas
from prototipo.http.contracts import (
    ChatRequest,
    ChatResponse,
    CompareChoiceRequest,
    CompareChoiceResponse,
    CompareRagasResponse,
    CompareRequest,
    CompareResponse,
    HealthResponse,
    RatingRequest,
    RatingResponse,
)
from prototipo.http.knowledge import probe_knowledge_base
from prototipo.http.auth import router as auth_router
from prototipo.http.lab import router as lab_router
from prototipo.http.libraries import libraries_inventory
from prototipo.http.runtime import probe_image_imports
from prototipo.http.api import try_fastapi_router
from prototipo.http.llm import runtime_llm_name
from prototipo.secrets import load_secrets

from fastapi import BackgroundTasks, FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

app = FastAPI(
    title="Prototipo tesis — contrato v1",
    description=(
        "Caja negra HTTP para testers. POST /v1/chat ejecuta S1–S4 "
        "(mensaje, tokens, índice, retrieve) y no arma el prompt por defecto."
    ),
    version="1.1.0",
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

_SAFE_PATHS = frozenset({"/v1/health", "/health"})


@app.middleware("http")
async def lab_request_guard(request: Request, call_next):
    from prototipo.http.request_context import bind_request, client_ip, reset_request

    token = bind_request(request)
    try:
        path = request.url.path
        if path not in _SAFE_PATHS:
            ip = client_ip(request)
            try:
                from prototipo.lab.store import get_store

                store = get_store()
                if store.ip_is_blocked(ip):
                    store.append_audit(
                        action="blocked",
                        entity="lab_blocked_ips",
                        entity_id=ip,
                        summary=f"rechazo de {path} desde {ip}",
                    )
                    return JSONResponse({"detail": "Acceso bloqueado."}, status_code=403)
            except Exception:
                pass
        return await call_next(request)
    finally:
        reset_request(token)


@app.get("/v1/health", response_model=HealthResponse)
@app.get("/health", response_model=HealthResponse, include_in_schema=False)
def health() -> HealthResponse:
    store = None
    db_name = "unknown"
    db_ok = True
    try:
        from prototipo.lab.store import get_store

        store = get_store()
        db_name = store.dialect
        db_ok = store.ping()
    except Exception:
        db_ok = False
    redis_ok = False
    try:
        from prototipo.data.agent import data_agent

        redis_ok = data_agent().backend_name() == "redis" and data_agent().ping()
    except Exception:
        redis_ok = False
    return HealthResponse(
        llm=runtime_llm_name(),
        db=db_name,
        db_ok=db_ok,
        redis_ok=redis_ok,
        ragas_engine=_ragas_engine_name(),
        release=_release_name(),
    )


def _release_name() -> str:
    import os

    return (os.environ.get("PROTOTIPO_RELEASE") or "1.1").strip() or "1.1"


def _ragas_engine_name() -> str:
    try:
        from prototipo.evaluation.non_human import resolve_engine

        return type(resolve_engine()).__name__
    except Exception:
        return "unavailable"


@app.get("/v1/phases")
@app.get("/phases", include_in_schema=False)
def phases() -> dict:
    return phase_catalog()


@app.get("/v1/libraries")
def libraries() -> dict:
    return libraries_inventory()


@app.get("/v1/runtime")
def runtime() -> dict:
    """Importa las libs S1–S7 y lista la KB ElMisio embebida. No carga MiniLM."""
    return probe_image_imports()


@app.get("/v1/knowledge")
def knowledge() -> dict:
    """Fuente de verdad: PDFs resumidos + FAISS copiados dentro de la imagen API."""
    return probe_knowledge_base()


@app.get("/v1/catalog")
def catalog() -> dict:
    """Técnicas, secuencias YAML y tipos de evaluación (Likert / comparación ≤3)."""
    return catalog_payload()


@app.get("/v1/prompts")
def prompts() -> dict:
    """Temas de KB y modelos de pregunta para el chat del participante (paso 3)."""
    return prompts_catalog()


@app.post("/v1/chat", response_model=ChatResponse)
@app.post("/chat", response_model=ChatResponse, include_in_schema=False)
def chat(body: ChatRequest) -> ChatResponse:
    return handle_chat(body)


@app.post("/v1/compare", response_model=CompareResponse)
def compare(body: CompareRequest, background_tasks: BackgroundTasks) -> CompareResponse:
    return handle_compare(body, background_tasks)


@app.post("/v1/compare/choice", response_model=CompareChoiceResponse)
def compare_choice(body: CompareChoiceRequest) -> CompareChoiceResponse:
    return handle_compare_choice(body.conversation_id, body.choice, body.participant_id)


@app.get("/v1/compare/ragas", response_model=CompareRagasResponse)
def compare_ragas(conversation_id: int | None = None) -> CompareRagasResponse:
    """Scores RAGAS de la conversación, para el radar del paso 4."""
    return handle_compare_ragas(conversation_id)


@app.post("/v1/chat/rating", response_model=RatingResponse)
@app.post("/chat/rating", response_model=RatingResponse, include_in_schema=False)
def chat_rating(body: RatingRequest) -> RatingResponse:
    count = store_rating(body.conversation_id, body.rating, body.comment)
    return RatingResponse(count=count)


_router = try_fastapi_router()
if _router is not None:
    app.include_router(_router)

app.include_router(auth_router)
app.include_router(lab_router)
load_secrets()
