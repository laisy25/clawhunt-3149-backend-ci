"""会员接口：创建 / 查询 / 列表（带缓存计数）/ 软删除。"""

from __future__ import annotations

import datetime as dt
import json
import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..cache import Cache, get_cache
from ..db import get_session
from ..models import AuditEvent, Member
from ..schemas import MemberCreate, MemberListOut, MemberOut, Tier

router = APIRouter(prefix="/members", tags=["members"])

COUNT_KEY = "members:count:{org_id}:{tier}"


def _count_key(org_id: uuid.UUID, tier: str | None) -> str:
    return COUNT_KEY.format(org_id=org_id, tier=tier or "all")


def _active(stmt):
    return stmt.where(Member.deleted_at.is_(None))


@router.post("", response_model=MemberOut, status_code=status.HTTP_201_CREATED)
def create_member(
    payload: MemberCreate,
    session: Session = Depends(get_session),
    cache: Cache = Depends(get_cache),
) -> MemberOut:
    member = Member(
        org_id=payload.org_id,
        site_id=payload.site_id,
        name=payload.name,
        tier=payload.tier,
        monthly_fee_cents=payload.monthly_fee_cents,
        created_by="api",
    )
    session.add(member)
    session.flush()
    session.add(
        AuditEvent(
            org_id=payload.org_id,
            member_id=member.id,
            action="member.create",
            payload=json.dumps({"tier": payload.tier}, ensure_ascii=False),
            created_by="api",
        )
    )
    session.commit()
    session.refresh(member)
    cache.delete(_count_key(payload.org_id, None))
    cache.delete(_count_key(payload.org_id, payload.tier))
    return MemberOut(**member.as_dict())


@router.get("/{member_id}", response_model=MemberOut)
def get_member(member_id: uuid.UUID, session: Session = Depends(get_session)) -> MemberOut:
    member = session.get(Member, member_id)
    if member is None or member.deleted_at is not None:
        raise HTTPException(status_code=404, detail="member not found")
    return MemberOut(**member.as_dict())


@router.get("", response_model=MemberListOut)
def list_members(
    org_id: uuid.UUID,
    tier: Tier | None = None,
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    session: Session = Depends(get_session),
    cache: Cache = Depends(get_cache),
) -> MemberListOut:
    stmt = _active(select(Member).where(Member.org_id == org_id))
    count_stmt = _active(select(func.count()).select_from(Member).where(Member.org_id == org_id))
    if tier:
        stmt = stmt.where(Member.tier == tier)
        count_stmt = count_stmt.where(Member.tier == tier)

    key = _count_key(org_id, tier)
    cached_total = cache.get_json(key)
    cache_hit = cached_total is not None
    if cache_hit:
        total = int(cached_total)
    else:
        total = int(session.execute(count_stmt).scalar_one())
        cache.set_json(key, total)

    rows = session.execute(
        stmt.order_by(Member.created_at.desc(), Member.id).limit(limit).offset(offset)
    ).scalars()
    return MemberListOut(
        items=[MemberOut(**row.as_dict()) for row in rows], total=total, cache_hit=cache_hit
    )


@router.delete("/{member_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_member(
    member_id: uuid.UUID,
    session: Session = Depends(get_session),
    cache: Cache = Depends(get_cache),
) -> Response:
    member = session.get(Member, member_id)
    if member is None or member.deleted_at is not None:
        raise HTTPException(status_code=404, detail="member not found")
    member.deleted_at = dt.datetime.now(dt.UTC)
    session.add(
        AuditEvent(
            org_id=member.org_id,
            member_id=member.id,
            action="member.soft_delete",
            payload="{}",
            created_by="api",
        )
    )
    session.commit()
    cache.delete(_count_key(member.org_id, None))
    return Response(status_code=status.HTTP_204_NO_CONTENT)
