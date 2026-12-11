"""corr_id, Loki client e informe ops-logs (sin Loki real)."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch

import pytest

fastapi = pytest.importorskip("fastapi")
from fastapi.testclient import TestClient

from prototipo.core.corr_id import bind_corr_id, ensure_corr_id, get_corr_id
from prototipo.core.json_logging import JsonCorrFormatter
from prototipo.http.app import app
from prototipo.http.loki_client import (
    LokiUnavailable,
    _parse_line,
    build_logql,
    query_range,
    rows_to_csv,
    summarize_rows,
)
from prototipo.lab.store import reset_store
from prototipo.workers.protocol import RedisWorkerClient


@pytest.fixture
def client(tmp_path: Path, monkeypatch):
    monkeypatch.delenv("TESIS_LAB_SEED", raising=False)
    monkeypatch.setenv("TESIS_ADMIN_USER", "admin")
    monkeypatch.setenv("TESIS_ADMIN_PASSWORD", "test-admin-pass")
    monkeypatch.setenv("TESIS_JWT_SECRET", "test-jwt-secret-32chars-minimum")
    from prototipo.lab.auth import login, reset_auth_state

    reset_auth_state()
    path = tmp_path / "lab.json"
    reset_store(path)
    tokens = login("admin", "test-admin-pass")
    api = TestClient(app)
    api.headers.update({"Authorization": f"Bearer {tokens['access_token']}"})
    return api


def test_corr_id_bind_and_ensure():
    with bind_corr_id("abc123"):
        assert get_corr_id() == "abc123"
        assert ensure_corr_id() == "abc123"
    assert get_corr_id() == ""
    with bind_corr_id("custom-id"):
        assert ensure_corr_id() == "custom-id"
        assert get_corr_id() == "custom-id"
    assert get_corr_id() == ""


def test_json_formatter_includes_corr_id():
    import logging

    with bind_corr_id("corr-xyz"):
        record = logging.LogRecord(
            name="t",
            level=logging.INFO,
            pathname=__file__,
            lineno=1,
            msg="hola",
            args=(),
            exc_info=None,
        )
        line = JsonCorrFormatter().format(record)
    data = json.loads(line)
    assert data["corr_id"] == "corr-xyz"
    assert data["msg"] == "hola"
    assert data["level"] == "INFO"


def test_submit_injects_corr_id(monkeypatch):
    class _Fake:
        def __init__(self) -> None:
            self.lists: dict[str, list[str]] = {}
            self.hash: dict[str, dict[str, str]] = {}

        def llen(self, key: str) -> int:
            return len(self.lists.get(key) or [])

        def lpush(self, key: str, value: str) -> int:
            self.lists.setdefault(key, []).insert(0, value)
            return 1

        def hset(self, key: str, mapping=None, **kwargs):
            self.hash.setdefault(key, {}).update(mapping or kwargs)

    fake = _Fake()
    client = RedisWorkerClient(
        "s4",
        remote_env="TESIS_S4_REMOTE",
        timeout_env="TESIS_S4_REMOTE_TIMEOUT_S",
        max_env="TESIS_S4_QUEUE_MAX",
        client=fake,
    )
    monkeypatch.setenv("TESIS_S4_QUEUE_MAX", "8")
    with bind_corr_id("from-api"):
        job_id = client.submit({"text": "hola"})
    raw = fake.lists["tesis:w:s4:jobs"][0]
    job = json.loads(raw)
    assert job["job_id"] == job_id
    assert job["corr_id"] == "from-api"


def test_build_logql_filters():
    q = build_logql(service="api", corr_id="cid1", level="ERROR")
    assert 'compose_service="api"' in q
    assert 'level="ERROR"' in q
    assert "cid1" in q
    workers = build_logql(service="workers")
    assert "worker-.*" in workers
    s4 = build_logql(service="worker-s4")
    assert "worker-s4-.*" in s4
    warn = build_logql(service="all", level="WARN")
    assert 'level="WARNING"' in warn


def test_parse_line_uvicorn_and_access():
    uv = _parse_line('INFO:     172.30.0.8:44766 - "GET /v1/lab/ops-logs HTTP/1.1" 200 OK')
    assert uv["level"] == "INFO"
    assert "GET /v1/lab/ops-logs" in uv["msg"]
    assert uv["msg"]

    err = _parse_line("ERROR: something broke corr_id=abcdef12 duration_ms=42")
    assert err["level"] == "ERROR"
    assert err["corr_id"] == "abcdef12"
    assert err["duration_ms"] == "42"

    access = _parse_line('172.30.0.8 - - [07/Dec/2026] "GET /health HTTP/1.1" 503 12')
    assert access["level"] == "ERROR"
    assert "GET /health" in access["msg"]

    plain = _parse_line("worker started listening")
    assert plain["level"] == "INFO"
    assert plain["msg"] == "worker started listening"


def test_summarize_rows():
    summary = summarize_rows(
        [
            {"level": "ERROR", "compose_service": "api"},
            {"level": "WARN", "compose_service": "api"},
            {"level": "INFO", "compose_service": "worker-s4-a"},
            {"level": "", "compose_service": ""},
        ]
    )
    assert summary["error_count"] == 1
    assert summary["warn_count"] == 1
    assert summary["total"] == 4
    assert summary["by_level"]["ERROR"] == 1
    assert summary["by_level"]["WARNING"] == 1
    assert summary["by_service"]["api"] == 2


def test_rows_to_csv_compact_and_meta():
    rows = [
        {
            "timestamp": "2026-01-01T00:00:00Z",
            "compose_service": "api",
            "container": "ELMISIO-TESIS-API",
            "level": "INFO",
            "corr_id": "c1",
            "msg": "ok",
            "line": '{"msg":"ok"}',
        }
    ]
    full = rows_to_csv(rows, format="full", window_label="1h", service="api")
    assert full.startswith("# window=1h")
    assert "line" in full.splitlines()[1]
    compact = rows_to_csv(rows, format="compact", window_label="20m", service="all")
    header = compact.splitlines()[1]
    assert "line" not in header.split(",")
    assert "msg" in header


def test_query_range_parses_loki_payload(monkeypatch):
    monkeypatch.setenv("TESIS_LOKI_URL", "http://loki:3100")
    ts = str(int(datetime(2026, 1, 1, tzinfo=timezone.utc).timestamp() * 1e9))
    payload = {
        "data": {
            "result": [
                {
                    "stream": {
                        "compose_service": "api",
                        "container": "ELMISIO-TESIS-API",
                    },
                    "values": [
                        [
                            ts,
                            json.dumps(
                                {
                                    "level": "INFO",
                                    "corr_id": "zz",
                                    "msg": "compare start",
                                }
                            ),
                        ]
                    ],
                }
            ]
        }
    }

    class _Resp:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def read(self):
            return json.dumps(payload).encode("utf-8")

    with patch("urllib.request.urlopen", return_value=_Resp()):
        rows = query_range(hours=1, service="api", limit=10)
    assert len(rows) == 1
    assert rows[0]["corr_id"] == "zz"
    assert rows[0]["compose_service"] == "api"
    assert rows[0].get("logger") == "" or "logger" in rows[0]


def test_query_range_unavailable_without_url(monkeypatch):
    monkeypatch.delenv("TESIS_LOKI_URL", raising=False)
    with pytest.raises(LokiUnavailable):
        query_range(hours=1)


def test_ops_logs_endpoints(client, monkeypatch):
    monkeypatch.setenv("TESIS_LOKI_URL", "http://loki:3100")
    fake_rows = [
        {
            "timestamp": "2026-01-01T00:00:01Z",
            "compose_service": "api",
            "container": "ELMISIO-TESIS-API",
            "level": "INFO",
            "corr_id": "c9",
            "msg": "hello",
            "line": "hello",
        }
    ]

    def _fake_query_range(**kwargs):
        return list(fake_rows)

    monkeypatch.setattr("prototipo.http.lab.query_range", _fake_query_range)
    listed = client.get("/v1/lab/ops-logs?hours=1&service=api")
    assert listed.status_code == 200
    body = listed.json()
    assert body["count"] == 1
    assert body["rows"][0]["corr_id"] == "c9"
    assert "summary" in body
    assert body["summary"]["total"] == 1

    csv_resp = client.get("/v1/lab/export/ops-logs-1h.csv?format=compact&service=api")
    assert csv_resp.status_code == 200
    assert "compose_service" in csv_resp.text
    assert csv_resp.text.startswith("# window=1h")


def test_ops_logs_unavailable(client, monkeypatch):
    monkeypatch.delenv("TESIS_LOKI_URL", raising=False)
    resp = client.get("/v1/lab/ops-logs")
    assert resp.status_code == 503
    detail = resp.json().get("detail") or {}
    code = detail.get("code") if isinstance(detail, dict) else None
    assert code == "LAB_OPS_LOGS_UNAVAILABLE"
