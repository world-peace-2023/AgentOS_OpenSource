"""Add soft-delete flag for model configs.

Revision ID: 20260612_0006
Revises: 20260612_0005
Create Date: 2026-06-12
"""
from alembic import op
import sqlalchemy as sa


revision = "20260612_0006"
down_revision = "20260612_0005"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "llm_configs",
        sa.Column("is_deleted", sa.Boolean(), nullable=False, server_default=sa.false()),
    )
    op.execute("UPDATE llm_configs SET is_deleted = true WHERE is_active = false")
    op.execute("UPDATE llm_configs SET is_active = true WHERE is_deleted = true")


def downgrade() -> None:
    op.drop_column("llm_configs", "is_deleted")
