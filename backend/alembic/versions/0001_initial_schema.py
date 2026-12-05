"""0001 初始 schema：会员 / 空间 / 审计。

Revision ID: 0001
Revises: None
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0001"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

UUID = postgresql.UUID(as_uuid=True)


def _unified_columns() -> list[sa.Column]:
    return [
        sa.Column("id", UUID, server_default=sa.text("gen_random_uuid()"), primary_key=True),
        sa.Column("org_id", UUID, nullable=False),
        sa.Column("site_id", UUID, nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("created_by", sa.String(length=64), nullable=False, server_default="system"),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
    ]


def upgrade() -> None:
    # 知识库工单要用向量扩展：镜像/托管库提供 pgvector 时启用，未提供的裸 PG16 上退化为 no-op，
    # 保证同一条迁移在所有环境都能 upgrade 成功。
    op.execute(
        """
        DO $$
        BEGIN
            IF EXISTS (SELECT 1 FROM pg_available_extensions WHERE name = 'vector') THEN
                CREATE EXTENSION IF NOT EXISTS vector;
            END IF;
        END
        $$;
        """
    )

    op.create_table(
        "member",
        *_unified_columns(),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("tier", sa.String(length=16), nullable=False, server_default="basic"),
        sa.Column("status", sa.String(length=16), nullable=False, server_default="active"),
        sa.Column(
            "monthly_fee_cents", sa.Integer(), nullable=False, server_default=sa.text("0")
        ),
        sa.CheckConstraint("monthly_fee_cents >= 0", name="ck_member_fee_non_negative"),
        sa.CheckConstraint("tier in ('basic', 'pro', 'enterprise')", name="ck_member_tier"),
    )
    op.create_index("ix_member_org_id", "member", ["org_id"])
    op.create_index(
        "ix_member_org_tier_active",
        "member",
        ["org_id", "tier"],
        postgresql_where=sa.text("deleted_at is null"),
    )

    op.create_table(
        "space",
        *_unified_columns(),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("capacity", sa.Integer(), nullable=False, server_default=sa.text("1")),
        sa.Column(
            "hourly_rate_cents", sa.Integer(), nullable=False, server_default=sa.text("0")
        ),
        sa.CheckConstraint("capacity > 0", name="ck_space_capacity_positive"),
        sa.CheckConstraint("hourly_rate_cents >= 0", name="ck_space_rate_non_negative"),
    )
    op.create_index("ix_space_org_id", "space", ["org_id"])

    op.create_table(
        "audit_event",
        *_unified_columns(),
        sa.Column(
            "member_id",
            UUID,
            sa.ForeignKey("member.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("action", sa.String(length=48), nullable=False),
        sa.Column("payload", sa.String(length=1024), nullable=False, server_default="{}"),
    )
    op.create_index("ix_audit_event_org_id", "audit_event", ["org_id"])
    op.create_index("ix_audit_event_member_id", "audit_event", ["member_id"])


def downgrade() -> None:
    op.drop_index("ix_audit_event_member_id", table_name="audit_event")
    op.drop_index("ix_audit_event_org_id", table_name="audit_event")
    op.drop_table("audit_event")
    op.drop_index("ix_space_org_id", table_name="space")
    op.drop_table("space")
    op.drop_index("ix_member_org_tier_active", table_name="member")
    op.drop_index("ix_member_org_id", table_name="member")
    op.drop_table("member")
