"""请求/响应模型。"""

from __future__ import annotations

import uuid
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

Tier = Literal["basic", "pro", "enterprise"]


class MemberCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    org_id: uuid.UUID
    site_id: uuid.UUID | None = None
    name: str = Field(min_length=1, max_length=120)
    tier: Tier = "basic"
    monthly_fee_cents: int = Field(default=0, ge=0, le=100_000_00)


class MemberOut(BaseModel):
    id: uuid.UUID
    org_id: uuid.UUID
    site_id: uuid.UUID | None = None
    name: str
    tier: Tier
    status: str = "active"
    monthly_fee_cents: int = 0
    created_at: str | None = None
    deleted_at: str | None = None


class MemberListOut(BaseModel):
    items: list[MemberOut]
    total: int
    cache_hit: bool = False


class SpaceOut(BaseModel):
    id: uuid.UUID
    org_id: uuid.UUID
    name: str
    capacity: int
    hourly_rate_cents: int


class HealthOut(BaseModel):
    status: Literal["ok", "degraded"]
    app_env: str
    service: str
    checks: dict[str, bool] = Field(default_factory=dict)
