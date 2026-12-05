"""空间接口：只读列表。"""

from __future__ import annotations

import datetime as dt
import uuid

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models import Space


def _space(org_id: uuid.UUID, name: str, *, deleted: bool = False) -> Space:
    return Space(
        org_id=org_id,
        name=name,
        capacity=6,
        hourly_rate_cents=18000,
        created_by="test",
        deleted_at=dt.datetime.now(dt.UTC) if deleted else None,
    )


def test_list_spaces_sorted_and_excludes_deleted(
    client: TestClient, db_session: Session, org_id: uuid.UUID
) -> None:
    db_session.add_all([_space(org_id, "B 会议室"), _space(org_id, "A 路演厅")])
    db_session.add(_space(org_id, "C 已删除", deleted=True))
    db_session.commit()

    resp = client.get("/api/v1/spaces", params={"org_id": str(org_id)})
    assert resp.status_code == 200
    names = [item["name"] for item in resp.json()]
    assert names == ["A 路演厅", "B 会议室"]


def test_list_spaces_respects_limit(
    client: TestClient, db_session: Session, org_id: uuid.UUID
) -> None:
    for index in range(3):
        db_session.add(_space(org_id, f"S{index}"))
    db_session.commit()

    resp = client.get("/api/v1/spaces", params={"org_id": str(org_id), "limit": 2})
    assert len(resp.json()) == 2


def test_list_spaces_validates_limit(client: TestClient, org_id: uuid.UUID) -> None:
    resp = client.get("/api/v1/spaces", params={"org_id": str(org_id), "limit": 0})
    assert resp.status_code == 422
