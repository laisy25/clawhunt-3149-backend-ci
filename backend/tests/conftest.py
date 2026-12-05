"""测试夹具：真实 PostgreSQL（有 DATABASE_URL 才跑）+ fakeredis 缓存。"""

from __future__ import annotations

import os
from collections.abc import Iterator

import fakeredis
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.cache import Cache, get_cache
from app.config import get_settings
from app.db import dispose_engine, get_engine, get_session
from app.main import create_app


@pytest.fixture(scope="session")
def database_url() -> str:
    url = os.environ.get("DATABASE_URL", "").strip()
    if not url:
        pytest.skip("DATABASE_URL 未设置：跳过需要数据库的用例")
    return url


@pytest.fixture(scope="session")
def engine(database_url: str):
    os.environ["DATABASE_URL"] = database_url
    get_settings.cache_clear()
    dispose_engine()
    eng = get_engine()
    try:
        with eng.connect() as conn:
            conn.execute(text("select 1"))
    except Exception as exc:  # noqa: BLE001 - 连不上就把依赖库的用例整体跳过
        dispose_engine()
        get_settings.cache_clear()
        pytest.skip(f"数据库不可达：{type(exc).__name__}")
    yield eng
    dispose_engine()
    get_settings.cache_clear()


@pytest.fixture()
def db_session(engine) -> Iterator[Session]:
    """每个用例一个外层事务，结束回滚，表里不留数据。"""
    conn = engine.connect()
    trans = conn.begin()
    session = Session(bind=conn, expire_on_commit=False, join_transaction_mode="create_savepoint")
    try:
        yield session
    finally:
        session.close()
        trans.rollback()
        conn.close()


@pytest.fixture()
def cache() -> Cache:
    return Cache(fakeredis.FakeRedis(decode_responses=True))


@pytest.fixture()
def client(db_session: Session, cache: Cache) -> Iterator[TestClient]:
    app = create_app()
    app.dependency_overrides[get_session] = lambda: db_session
    app.dependency_overrides[get_cache] = lambda: cache
    # 不用 with：避免触发 lifespan 关闭进程级引擎，影响会话级夹具
    yield TestClient(app)
    app.dependency_overrides.clear()


@pytest.fixture()
def org_id():
    import uuid

    return uuid.uuid4()


@pytest.fixture()
def site_id():
    import uuid

    return uuid.uuid4()
