"""健康检查与探针。"""

from __future__ import annotations

import fakeredis
import pytest
from fastapi.testclient import TestClient

from app.cache import Cache, get_cache
from app.config import get_settings
from app.main import create_app
from app.probes import probe_cache, probe_database


def test_healthz_is_alive(client: TestClient) -> None:
    resp = client.get("/healthz")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "ok"
    assert body["service"] == "member-space-backend"
    assert body["app_env"] in {"ci", "dev", "prod"}


def test_healthz_reports_ci_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("APP_ENV", "ci")
    get_settings.cache_clear()
    try:
        body = TestClient(create_app()).get("/healthz").json()
        assert body["app_env"] == "ci"
    finally:
        get_settings.cache_clear()


def test_ready_ok(client: TestClient) -> None:
    resp = client.get("/healthz/ready")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "ok"
    assert body["checks"] == {"database": True, "cache": True}


def test_ready_degraded_when_cache_down(client: TestClient) -> None:
    class BrokenCache(Cache):
        def __init__(self) -> None:  # noqa: D107 - 测试替身不建连接
            pass

        def ping(self) -> bool:
            return False

    app = client.app
    app.dependency_overrides[get_cache] = BrokenCache
    try:
        resp = client.get("/healthz/ready")
    finally:
        app.dependency_overrides.pop(get_cache, None)
    assert resp.status_code == 503
    assert resp.json()["status"] == "degraded"
    assert resp.json()["checks"]["cache"] is False


def test_probe_database_ok(db_session) -> None:
    assert probe_database(db_session) == {"ok": True, "detail": "select 1"}


def test_probe_database_failure_when_session_broken() -> None:
    class BrokenSession:
        def execute(self, *_args, **_kwargs):
            raise RuntimeError("connection lost")

    assert probe_database(BrokenSession()) == {"ok": False, "detail": "RuntimeError"}


def test_probe_cache_ok() -> None:
    cache = Cache(fakeredis.FakeRedis(decode_responses=True))
    assert probe_cache(cache) == {"ok": True, "detail": "ping"}


def test_probe_cache_down(monkeypatch: pytest.MonkeyPatch) -> None:
    cache = Cache(fakeredis.FakeRedis(decode_responses=True))

    def boom(*_args, **_kwargs):
        raise ConnectionError("down")

    monkeypatch.setattr(cache.client, "ping", boom)
    assert probe_cache(cache) == {"ok": False, "detail": "unreachable"}
