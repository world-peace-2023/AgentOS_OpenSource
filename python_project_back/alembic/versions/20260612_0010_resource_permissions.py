"""Add resource permissions.

Revision ID: 20260612_0010
Revises: 20260612_0009
Create Date: 2026-06-12
"""
from alembic import op
import sqlalchemy as sa


revision = "20260612_0010"
down_revision = "20260612_0009"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "resource_permissions",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False, comment="授权ID"),
        sa.Column("resource_type", sa.String(length=30), nullable=False, comment="资源类型"),
        sa.Column("resource_id", sa.Integer(), nullable=False, comment="资源ID"),
        sa.Column("owner_user_id", sa.Integer(), nullable=False, comment="资源拥有者"),
        sa.Column("grantee_user_id", sa.Integer(), nullable=False, comment="被授权用户"),
        sa.Column("permission", sa.String(length=20), nullable=False, server_default="read", comment="权限"),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true(), comment="是否启用"),
        sa.Column("created_at", sa.TIMESTAMP(), server_default=sa.func.now(), nullable=True, comment="创建时间"),
        sa.Column("updated_at", sa.TIMESTAMP(), server_default=sa.func.now(), nullable=True, comment="更新时间"),
        sa.ForeignKeyConstraint(["owner_user_id"], ["users.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["grantee_user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_resource_permissions_lookup",
        "resource_permissions",
        ["resource_type", "resource_id", "grantee_user_id", "is_active"],
        unique=False,
    )
    op.create_index(
        "ux_resource_permissions_unique_active",
        "resource_permissions",
        ["resource_type", "resource_id", "grantee_user_id"],
        unique=True,
    )


def downgrade() -> None:
    op.drop_index("ux_resource_permissions_unique_active", table_name="resource_permissions")
    op.drop_index("ix_resource_permissions_lookup", table_name="resource_permissions")
    op.drop_table("resource_permissions")
