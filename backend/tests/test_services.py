"""真服务集成断言：CI 里断言迁移已执行、pgvector 与 Redis 真的可用。"""

from __future__ import annotations

import os

import pytest
from fastapi.testclient import TestClient
from redis import Redis
from sqlalchemy import text

from app.main import create_app

EXPECTED_TABLES = {"member", "space", "audit_event", "alembic_version"}


def test_migration_applied(db_session) -> None:
    revision = db_session.execute(text("select version_num from alembic_version")).scalar_one()
    assert revision == "0001"


def test_expected_tables_exist(db_session) -> None:
    rows = (
        db_session.execute(text("select tablename from pg_tables where schemaname = 'public'"))
        .scalars()
        .all()
    )
    assert set(rows) >= EXPECTED_TABLES


def test_soft_delete_partial_index_exists(db_session) -> None:
    rows = (
        db_session.execute(text("select indexname from pg_indexes where tablename = 'member'"))
        .scalars()
        .all()
    )
    assert "ix_member_org_tier_active" in set(rows)


def test_check_constraints_protect_tier(db_session) -> None:
    from sqlalchemy.exc import IntegrityError

    with pytest.raises(IntegrityError):
        db_session.execute(
            text(
                "insert into member (org_id, name, tier) values (gen_random_uuid(), 'x', 'platinum')"
            )
        )


def test_pgvector_extension_available_in_ci_image(db_session) -> None:
    if os.environ.get("EXPECT_PGVECTOR") != "1":
        pytest.skip("本机未要求 pgvector（镜像 pgvector/pgvector:pg16 才断言）")
    installed = db_session.execute(
        text("select count(*) from pg_extension where extname = 'vector'")
    ).scalar_one()
    assert installed == 1, "迁移应在提供 pgvector 的镜像上启用 vector 扩展"


def test_redis_service_reachable() -> None:
    if os.environ.get("EXPECT_REDIS") != "1":
        pytest.skip("本机未要求真实 Redis")
    client = Redis.from_url(os.environ["REDIS_URL"], decode_responses=True)
    try:
        assert client.ping() is True
        client.set("ci:smoke", "ok", ex=30)
        assert client.get("ci:smoke") == "ok"
    finally:
        client.close()


def test_ready_endpoint_with_real_dependencies() -> None:
    if os.environ.get("EXPECT_REDIS") != "1":
        pytest.skip("需要真实的 PostgreSQL 与 Redis 服务容器")
    resp = TestClient(create_app()).get("/healthz/ready")
    assert resp.status_code == 200, resp.text
    assert resp.json()["checks"] == {"database": True, "cache": True}
