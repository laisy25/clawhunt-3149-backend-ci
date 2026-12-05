"""空间接口：只读列表，证明迁移建的第二张表可用。"""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db import get_session
from ..models import Space
from ..schemas import SpaceOut

router = APIRouter(prefix="/spaces", tags=["spaces"])


@router.get("", response_model=list[SpaceOut])
def list_spaces(
    org_id: uuid.UUID,
    limit: int = Query(default=20, ge=1, le=100),
    session: Session = Depends(get_session),
) -> list[SpaceOut]:
    stmt = (
        select(Space)
        .where(Space.org_id == org_id, Space.deleted_at.is_(None))
        .order_by(Space.name)
        .limit(limit)
    )
    rows = session.execute(stmt).scalars()
    return [
        SpaceOut(
            id=row.id,
            org_id=row.org_id,
            name=row.name,
            capacity=row.capacity,
            hourly_rate_cents=row.hourly_rate_cents,
        )
        for row in rows
    ]
