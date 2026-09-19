import os
import sys
from pathlib import Path

import pytest

# Los tests no llaman a Claude aunque exista prototipo/.env
os.environ["TESIS_DISABLE_LIVE_LLM"] = "1"
os.environ["TESIS_S5_WARMUP"] = "0"
os.environ["TESIS_S5_CACHE"] = "0"

TESIS_ROOT = Path(__file__).resolve().parents[2]
if str(TESIS_ROOT) not in sys.path:
    sys.path.insert(0, str(TESIS_ROOT))


@pytest.fixture(autouse=True)
def tesis_admin_env(monkeypatch):
    monkeypatch.setenv("TESIS_ADMIN_USER", "admin")
    monkeypatch.setenv("TESIS_ADMIN_PASSWORD", "test-admin-pass")
    monkeypatch.setenv("TESIS_JWT_SECRET", "test-jwt-secret-32chars-minimum")
    monkeypatch.delenv("TESIS_REDIS_URL", raising=False)
    monkeypatch.delenv("TESIS_LAB_IMPORT_JSON", raising=False)
    monkeypatch.setenv("TESIS_DATABASE_URL", "sqlite:///:memory:")
    monkeypatch.delenv("TESIS_LAB_PATH", raising=False)
    from prototipo.lab.auth import reset_auth_state
    from prototipo.lab.store import reset_store

    reset_auth_state()
    reset_store(url="sqlite:///:memory:")


@pytest.fixture(scope="session")
def elmisio_retrieval_stack():
    """Carga MiniLM + FAISS + BM25 una vez. Sin KB: KnowledgeBaseMissingError (no skip)."""
    from prototipo.adapters.elmisio.retrieval_stack import load_retrieval_stack

    return load_retrieval_stack()
