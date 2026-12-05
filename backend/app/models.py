"""数据模型：统一含 id / org_id / site_id / 审计字段与软删除。"""

from __future__ import annotations

import datetime as dt
import uuid
from typing import Any

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Integer, String, func
from sqlalchemy.dialects.postgresql import UUID as PgUUID
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


class UnifiedColumns:
    """约定列：所有业务表都带这一组。"""

    id: Mapped[uuid.UUID] = mapped_column(
        PgUUID(as_uuid=True), primary_key=True, server_default=func.gen_random_uuid()
    )
    org_id: Mapped[uuid.UUID] = mapped_column(PgUUID(as_uuid=True), nullable=False, index=True)
    site_id: Mapped[uuid.UUID | None] = mapped_column(PgUUID(as_uuid=True), nullable=True)
    created_at: Mapped[dt.datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    created_by: Mapped[str] = mapped_column(String(64), nullable=False, default="system")
    updated_at: Mapped[dt.datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now()
    )
    deleted_at: Mapped[dt.datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class Member(UnifiedColumns, Base):
    __tablename__ = "member"

    name: Mapped[str] = mapped_column(String(120), nullable=False)
    tier: Mapped[str] = mapped_column(String(16), nullable=False, default="basic")
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="active")
    # 金额一律以「分」存整数
    monthly_fee_cents: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    __table_args__ = (
        CheckConstraint("monthly_fee_cents >= 0", name="ck_member_fee_non_negative"),
        CheckConstraint("tier in ('basic', 'pro', 'enterprise')", name="ck_member_tier"),
    )

    def as_dict(self) -> dict[str, Any]:
        return {
            "id": str(self.id),
            "org_id": str(self.org_id),
            "site_id": str(self.site_id) if self.site_id else None,
            "name": self.name,
            "tier": self.tier,
            "status": self.status,
            "monthly_fee_cents": self.monthly_fee_cents,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "deleted_at": self.deleted_at.isoformat() if self.deleted_at else None,
        }


class Space(UnifiedColumns, Base):
    __tablename__ = "space"

    name: Mapped[str] = mapped_column(String(120), nullable=False)
    capacity: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    hourly_rate_cents: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    __table_args__ = (
        CheckConstraint("capacity > 0", name="ck_space_capacity_positive"),
        CheckConstraint("hourly_rate_cents >= 0", name="ck_space_rate_non_negative"),
    )

    def as_dict(self) -> dict[str, Any]:
        return {
            "id": str(self.id),
            "org_id": str(self.org_id),
            "name": self.name,
            "capacity": self.capacity,
            "hourly_rate_cents": self.hourly_rate_cents,
        }


class AuditEvent(UnifiedColumns, Base):
    """最小审计表：给后续工单留对接点。"""

    __tablename__ = "audit_event"

    member_id: Mapped[uuid.UUID | None] = mapped_column(
        PgUUID(as_uuid=True), ForeignKey("member.id", ondelete="SET NULL"), nullable=True
    )
    action: Mapped[str] = mapped_column(String(48), nullable=False)
    payload: Mapped[str] = mapped_column(String(1024), nullable=False, default="{}")

    def as_dict(self) -> dict[str, Any]:
        return {"id": str(self.id), "action": self.action, "payload": self.payload}
