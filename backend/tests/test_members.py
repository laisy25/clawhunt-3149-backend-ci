"""会员接口：创建 / 查询 / 列表 / 软删除。"""

from __future__ import annotations

import uuid

from fastapi.testclient import TestClient


def _payload(org_id: uuid.UUID, **over: object) -> dict:
    body = {
        "org_id": str(org_id),
        "name": "虚构会员 A",
        "tier": "pro",
        "monthly_fee_cents": 128800,
    }
    body.update(over)
    return body


def test_create_member_returns_201(client: TestClient, org_id: uuid.UUID) -> None:
    resp = client.post("/api/v1/members", json=_payload(org_id))
    assert resp.status_code == 201, resp.text
    body = resp.json()
    assert body["name"] == "虚构会员 A"
    assert body["tier"] == "pro"
    assert body["monthly_fee_cents"] == 128800
    assert body["status"] == "active"
    assert body["created_at"]
    assert uuid.UUID(body["id"])


def test_create_member_rejects_unknown_tier(client: TestClient, org_id: uuid.UUID) -> None:
    resp = client.post("/api/v1/members", json=_payload(org_id, tier="platinum"))
    assert resp.status_code == 422


def test_create_member_rejects_negative_fee(client: TestClient, org_id: uuid.UUID) -> None:
    resp = client.post("/api/v1/members", json=_payload(org_id, monthly_fee_cents=-1))
    assert resp.status_code == 422


def test_create_member_rejects_extra_field(client: TestClient, org_id: uuid.UUID) -> None:
    resp = client.post("/api/v1/members", json=_payload(org_id, phone="13800000000"))
    assert resp.status_code == 422


def test_get_member_roundtrip(client: TestClient, org_id: uuid.UUID) -> None:
    created = client.post("/api/v1/members", json=_payload(org_id)).json()
    resp = client.get(f"/api/v1/members/{created['id']}")
    assert resp.status_code == 200
    assert resp.json()["id"] == created["id"]


def test_get_member_missing_returns_404(client: TestClient) -> None:
    assert client.get(f"/api/v1/members/{uuid.uuid4()}").status_code == 404


def test_list_members_filters_by_tier(client: TestClient, org_id: uuid.UUID) -> None:
    client.post("/api/v1/members", json=_payload(org_id, name="basic-1", tier="basic"))
    client.post("/api/v1/members", json=_payload(org_id, name="pro-1", tier="pro"))
    resp = client.get("/api/v1/members", params={"org_id": str(org_id), "tier": "pro"})
    assert resp.status_code == 200
    body = resp.json()
    assert body["total"] == 1
    assert [item["tier"] for item in body["items"]] == ["pro"]


def test_list_members_paginates(client: TestClient, org_id: uuid.UUID) -> None:
    for index in range(3):
        client.post("/api/v1/members", json=_payload(org_id, name=f"m{index}"))
    first = client.get(
        "/api/v1/members", params={"org_id": str(org_id), "limit": 2, "offset": 0}
    ).json()
    second = client.get(
        "/api/v1/members", params={"org_id": str(org_id), "limit": 2, "offset": 2}
    ).json()
    assert first["total"] == 3
    assert len(first["items"]) == 2
    assert len(second["items"]) == 1
    assert first["items"][0]["id"] != second["items"][0]["id"]


def test_list_members_second_call_hits_cache(client: TestClient, org_id: uuid.UUID) -> None:
    client.post("/api/v1/members", json=_payload(org_id))
    params = {"org_id": str(org_id)}
    first = client.get("/api/v1/members", params=params).json()
    second = client.get("/api/v1/members", params=params).json()
    assert first["cache_hit"] is False
    assert second["cache_hit"] is True
    assert second["total"] == first["total"] == 1


def test_create_member_invalidates_cached_total(client: TestClient, org_id: uuid.UUID) -> None:
    params = {"org_id": str(org_id)}
    assert client.get("/api/v1/members", params=params).json()["total"] == 0
    client.post("/api/v1/members", json=_payload(org_id))
    assert client.get("/api/v1/members", params=params).json()["total"] == 1


def test_soft_delete_hides_member(client: TestClient, org_id: uuid.UUID) -> None:
    created = client.post("/api/v1/members", json=_payload(org_id)).json()
    assert client.delete(f"/api/v1/members/{created['id']}").status_code == 204
    assert client.get(f"/api/v1/members/{created['id']}").status_code == 404
    listed = client.get("/api/v1/members", params={"org_id": str(org_id)}).json()
    assert listed["total"] == 0
    assert listed["items"] == []


def test_delete_missing_member_returns_404(client: TestClient) -> None:
    assert client.delete(f"/api/v1/members/{uuid.uuid4()}").status_code == 404


def test_get_member_rejects_bad_uuid(client: TestClient) -> None:
    assert client.get("/api/v1/members/not-a-uuid").status_code == 422
