"""Vistas admin materializadas: disco atómico + punteros Redis + HTTP /stats liviano."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

fastapi = pytest.importorskip("fastapi")
from fastapi.testclient import TestClient

from prototipo.data.admin_views.index import AdminViewIndex, reset_admin_view_index
from prototipo.data.admin_views.materialize import ADMIN_VIEW_IDS, build_view_payload
from prototipo.data.admin_views.store import AdminViewStore
from prototipo.data.agent import reset_data_agent
from prototipo.data.cache.factory import reset_cache
from prototipo.data.ledger import ensure_ledger
from prototipo.http.app import app
from prototipo.lab.auth import login, reset_auth_state
from prototipo.lab.seed import demo_state
from prototipo.lab.store import reset_store


@pytest.fixture
def views_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    root = tmp_path / "admin-views"
    root.mkdir()
    monkeypatch.setenv("TESIS_ADMIN_VIEWS_DIR", str(root))
    monkeypatch.setenv("TESIS_REDIS_URL", "")
    reset_cache("")
    reset_data_agent()
    reset_admin_view_index()
    return root


@pytest.fixture
def client(tmp_path: Path, views_dir: Path, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.delenv("TESIS_LAB_SEED", raising=False)
    monkeypatch.setenv("TESIS_ADMIN_USER", "admin")
    monkeypatch.setenv("TESIS_ADMIN_PASSWORD", "test-admin-pass")
    monkeypatch.setenv("TESIS_JWT_SECRET", "test-jwt-secret-32chars-minimum")
    reset_auth_state()
    reset_store(tmp_path / "lab.json")
    tokens = login("admin", "test-admin-pass")
    api = TestClient(app)
    api.headers.update({"Authorization": f"Bearer {tokens['access_token']}"})
    return api


def test_store_atomic_write_and_sha(views_dir: Path):
    store = AdminViewStore(views_dir)
    meta = store.write("panel", 7, {"view": "panel", "ok": True})
    assert Path(meta["path"]).is_file()
    assert meta["bytes"] > 0
    assert len(meta["sha256"]) == 64
    loaded = store.read(meta["path"], expect_sha256=meta["sha256"])
    assert loaded["ok"] is True


def test_pointer_hit_miss_rebuild(views_dir: Path):
    store = AdminViewStore(views_dir)
    index = AdminViewIndex(store)
    state = demo_state()
    ensure_ledger(state)
    state["data_ledger"]["revision"] = 3
    calls = {"n": 0}

    def compute():
        calls["n"] += 1
        return build_view_payload("panel", state)

    payload1, ptr1 = index.get_or_rebuild("panel", state, compute)
    assert calls["n"] == 1
    assert ptr1["revision"] == 3
    assert Path(ptr1["path"]).is_file()
    assert "totals" in payload1

    payload2, ptr2 = index.get_or_rebuild("panel", state, compute)
    assert calls["n"] == 1  # hit Redis+disco
    assert ptr2["sha256"] == ptr1["sha256"]
    assert payload2["revision"] == 3

    # Simula eviction Redis: borra puntero, disco sigue → rebuild lee disco? 
    # get_pointer miss → compute de nuevo (lazy rebuild).
    from prototipo.data import keys
    from prototipo.data.agent import data_agent

    data_agent().cache.delete(keys.admin_view("panel", 3))
    payload3, _ptr3 = index.get_or_rebuild("panel", state, compute)
    assert calls["n"] == 2
    assert payload3["view"] == "panel"


def test_build_all_view_ids(views_dir: Path):
    state = demo_state()
    ensure_ledger(state)
    for view_id in ADMIN_VIEW_IDS:
        payload = build_view_payload(view_id, state)
        assert payload["view"] == view_id
        assert "revision" in payload


def test_stats_does_not_embed_full_state(client: TestClient):
    body = client.get("/v1/lab/stats").json()
    assert "totals" in body
    assert "methods" in body
    assert "alerts" in body
    assert "state" not in body
    assert body.get("view") == "panel"


def test_admin_views_http(client: TestClient, views_dir: Path):
    index = client.get("/v1/lab/admin/views").json()
    assert "views" in index
    assert set(index["views"].keys()) == set(ADMIN_VIEW_IDS)
    for view_id in ADMIN_VIEW_IDS:
        meta = client.get(f"/v1/lab/admin/views/{view_id}/meta").json()
        assert meta["view"] == view_id
        assert Path(meta["path"]).is_file()
        body = client.get(f"/v1/lab/admin/views/{view_id}").json()
        assert body["view"] == view_id
        # Puntero Redis: meta.bytes debe ser chico respecto a no embeber contextos masivos.
        assert int(meta["bytes"]) < 5_000_000


def test_admin_view_unknown(client: TestClient):
    resp = client.get("/v1/lab/admin/views/no-existe")
    assert resp.status_code == 404


def test_pointer_json_is_small(views_dir: Path):
    store = AdminViewStore(views_dir)
    index = AdminViewIndex(store)
    state = demo_state()
    ensure_ledger(state)
    state["data_ledger"]["revision"] = 1
    _, ptr = index.get_or_rebuild("panel", state, lambda: build_view_payload("panel", state))
    raw = json.dumps(ptr)
    assert len(raw.encode("utf-8")) < 800
    assert "path" in ptr and "sha256" in ptr
