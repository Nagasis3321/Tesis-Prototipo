FROM python:3.11-slim

WORKDIR /app

ENV DEBIAN_FRONTEND=noninteractive

RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc g++ libgomp1 libpq-dev \
    && rm -rf /var/lib/apt/lists/*

COPY ChatBot_ElMisio-GitLab/backend/Requirements.txt /tmp/Requirements.txt
COPY prototipo/deploy/requirements-s-phases.txt /tmp/requirements-s-phases.txt

# Torch CPU: el wheel CUDA (~2 GB nvidia_*) tumba BuildKit en Docker Desktop con poca RAM.
# MiniLM / S5 no necesitan GPU en este prototipo.
RUN pip install --no-cache-dir --upgrade pip \
    && pip install --no-cache-dir torch==2.8.0 --index-url https://download.pytorch.org/whl/cpu \
    && grep -ivE '^torch([=<>]|[[:space:]]|$)' /tmp/Requirements.txt > /tmp/Requirements.notorch.txt \
    && pip install --no-cache-dir -r /tmp/Requirements.notorch.txt \
    && pip install --no-cache-dir -r /tmp/requirements-s-phases.txt \
    # Reafirmar stack HF coherente: ST 5.1 + CrossEncoder/DistilBART.
    && pip install --no-cache-dir --force-reinstall \
        "transformers==4.55.1" \
        "huggingface-hub==0.34.4" \
        "tokenizers==0.21.4" \
        "datasets==2.21.0" \
        "ragas==0.2.15" \
    # ragas/langchain pueden subir SQLAlchemy a 2.1 (exige paquete psycopg v3).
    && pip install --no-cache-dir --force-reinstall \
        "sqlalchemy==2.0.43" \
        "psycopg2-binary==2.9.10"

# HF_HOME solo: el hub vive en $HF_HOME/hub (layout canónico).
# No pisar HUGGINGFACE_HUB_CACHE/TRANSFORMERS_CACHE al mismo path: rompe local_files_only.
ENV HF_HOME=/app/.hf-cache
ENV SENTENCE_TRANSFORMERS_HOME=/app/.hf-cache
ENV TOKENIZERS_PARALLELISM=false
ENV OMP_NUM_THREADS=2
ENV MKL_NUM_THREADS=2
ENV OPENBLAS_NUM_THREADS=2
ENV NUMEXPR_NUM_THREADS=2
ENV TESIS_TORCH_NUM_THREADS=2
# Menos arenas glibc → menos RSS bajo threads de torch/OMP.
ENV MALLOC_ARENA_MAX=2

# MiniLM (S4) + SentenceTransformer (pruning) en esta capa: rebuilds de código no re-descargan.
RUN python -c "from langchain_huggingface import HuggingFaceEmbeddings as E; E(model_name='sentence-transformers/all-MiniLM-L6-v2')" \
    && python -c "from sentence_transformers import SentenceTransformer as S; S('sentence-transformers/all-MiniLM-L6-v2')"

# Pesos S5 freeze_six (LLMLingua-2, CrossEncoder, DistilBART). Best-effort: si falla uno, sigue.
RUN python - <<'PY'
from huggingface_hub import snapshot_download
models = [
    "microsoft/llmlingua-2-bert-base-multilingual-cased-meetingbank",
    "cross-encoder/mmarco-mMiniLMv2-L12-H384-v1",
    "sshleifer/distilbart-cnn-12-6",
]
for name in models:
    try:
        snapshot_download(repo_id=name)
        print("baked", name)
    except Exception as exc:
        print("skip", name, type(exc).__name__, exc)
PY

# Incluye prototipo/workers (s4, pruning, llmlingua, summarization) en la misma imagen.
COPY prototipo /app/prototipo
COPY ChatBot_ElMisio-GitLab/backend /app/ChatBot_ElMisio-GitLab/backend

ENV PYTHONPATH=/app
ENV PYTHONUNBUFFERED=1
ENV GIT_PYTHON_REFRESH=quiet
ENV ELMISIO_BACKEND_ROOT=/app/ChatBot_ElMisio-GitLab/backend

# Falla el build si faltan workers (API orquestador + cajas remotas).
RUN python -c "import prototipo.workers.protocol, prototipo.workers.s4_worker, prototipo.workers.pruning_worker, prototipo.workers.llmlingua_worker, prototipo.workers.summarization_worker"

# Falla el build si no entraron los PDFs de trámites + FAISS (fuente de verdad ElMisio).
RUN python -m prototipo.http.knowledge

EXPOSE 8000

# Arranque más largo: carga stack + LLMLingua en lifespan (paquete B).
HEALTHCHECK --interval=15s --timeout=8s --start-period=180s --retries=12 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/v1/health')"

CMD ["uvicorn", "prototipo.http.app:app", "--host", "0.0.0.0", "--port", "8000"]
