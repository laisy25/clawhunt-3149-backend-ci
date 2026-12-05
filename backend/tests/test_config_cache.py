"""配置、缓存与数据库会话工厂。"""

from __future__ import annotations

import fakeredis
import pytest
from sqlalchemy import Engine
from sqlalchemy.orm import Session

from app import cache as cache_module
from app import db as db_module
from app.cache import Cache, build_cache, close_cache, get_cache
from app.config import Settings, get_settings


@pytest.fixture(autouse=True)
def _reset_settings():
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


def test_settings_read_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("APP_ENV", "ci")
    monkeypatch.setenv("COV_MIN", "85")
    monkeypatch.setenv("DATABASE_URL", "postgresql+psycopg://u:p@127.0.0.1:1/db")
    monkeypatch.setenv("REDIS_URL", "redis://127.0.0.1:6390/3")
    settings = Settings()
    assert settings.app_env == "ci"
    assert settings.is_ci is True
    assert settings.cov_min == 85
    assert settings.database_url.endswith("/db")
    assert settings.redis_url.endswith("/3")


def test_settings_defaults_are_dev(monkeypatch: pytest.MonkeyPatch) -> None:
    for key in ("APP_ENV", "COV_MIN", "REDIS_URL", "DATABASE_URL"):
        monkeypatch.delenv(key, raising=False)
    settings = Settings()
    assert settings.app_env == "dev"
    assert settings.is_ci is False
    assert settings.cov_min == 80
    assert settings.cache_ttl_seconds == 60


def test_cache_json_roundtrip(cache: Cache) -> None:
    assert cache.get_json("k") is None
    cache.set_json("k", {"total": 3}, ttl_seconds=5)
    assert cache.get_json("k") == {"total": 3}
    assert cache.delete("k") == 1
    assert cache.get_json("k") is None


def test_cache_ignores_broken_json(cache: Cache) -> None:
    cache.client.set("bad", "not-json")
    assert cache.get_json("bad") is None


def test_cache_ping_false_when_client_raises(monkeypatch: pytest.MonkeyPatch) -> None:
    fake = fakeredis.FakeRedis(decode_responses=True)
    monkeypatch.setattr(fake, "ping", _raise_connection_error)
    assert Cache(fake).ping() is False


def test_cache_close_swallows_errors(monkeypatch: pytest.MonkeyPatch) -> None:
    fake = fakeredis.FakeRedis(decode_responses=True)
    monkeypatch.setattr(fake, "close", _raise_connection_error)
    Cache(fake).close()


def _raise_connection_error(*_args, **_kwargs):
    raise ConnectionError("connection lost")


def test_get_cache_singleton(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("REDIS_URL", "redis://127.0.0.1:6390/0")
    get_settings.cache_clear()
    close_cache()
    first = get_cache()
    second = get_cache()
    try:
        assert first is second
        assert first.client.connection_pool.connection_kwargs["port"] == 6390
    finally:
        close_cache()
    assert cache_module._cache is None  # noqa: SLF001 - 断言单例已清空


def test_build_cache_uses_settings_url(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("REDIS_URL", "redis://127.0.0.1:6391/1")
    get_settings.cache_clear()
    built = build_cache()
    try:
        assert built.client.connection_pool.connection_kwargs["db"] == 1
    finally:
        built.close()


def test_engine_and_session_factory(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DATABASE_URL", "postgresql+psycopg://u:p@127.0.0.1:1/db")
    get_settings.cache_clear()
    db_module.dispose_engine()
    engine = db_module.get_engine()
    try:
        assert isinstance(engine, Engine)
        assert db_module.get_engine() is engine
        factory = db_module.get_session_factory()
        assert db_module.get_session_factory() is factory
        session = next(db_module.get_session())
        assert isinstance(session, Session)
        session.close()
    finally:
        db_module.dispose_engine()


def test_dispose_engine_resets_singletons() -> None:
    db_module.dispose_engine()
    assert db_module._engine is None  # noqa: SLF001
    assert db_module._session_factory is None  # noqa: SLF001
