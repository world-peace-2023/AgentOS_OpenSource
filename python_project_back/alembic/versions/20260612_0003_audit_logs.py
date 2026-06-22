"""audit logs

Revision ID: 20260612_0003
Revises: 20260612_0002
Create Date: 2026-06-12
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "20260612_0003"
down_revision: Union[str, None] = "20260612_0002"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "audit_logs",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False, comment="审计ID"),
        sa.Column("user_id", sa.Integer(), nullable=True, comment="用户ID"),
        sa.Column("organization_id", sa.Integer(), nullable=True, comment="组织ID"),
        sa.Column("resource_type", sa.String(length=50), nullable=False, comment="资源类型"),
        sa.Column("resource_id", sa.String(length=100), nullable=True, comment="资源ID"),
        sa.Column("action", sa.String(length=80), nullable=False, comment="操作"),
        sa.Column("request_id", sa.String(length=100), nullable=True, comment="请求ID"),
        sa.Column("ip", sa.String(length=80), nullable=True, comment="IP"),
        sa.Column("user_agent", sa.String(length=500), nullable=True, comment="User-Agent"),
        sa.Column("audit_metadata", sa.JSON(), nullable=True, comment="审计元数据"),
        sa.Column("created_at", sa.TIMESTAMP(), nullable=True, server_default=sa.text("CURRENT_TIMESTAMP"), comment="创建时间"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_audit_logs_user_action", "audit_logs", ["user_id", "action"], unique=False)
    op.create_index("ix_audit_logs_resource", "audit_logs", ["resource_type", "resource_id"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_audit_logs_resource", table_name="audit_logs")
    op.drop_index("ix_audit_logs_user_action", table_name="audit_logs")
    op.drop_table("audit_logs")
