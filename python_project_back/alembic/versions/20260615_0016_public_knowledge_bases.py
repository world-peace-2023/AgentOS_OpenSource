"""Add public knowledge bases.

Revision ID: 20260615_0016
Revises: 20260613_0015
Create Date: 2026-06-15
"""
from alembic import op
import sqlalchemy as sa


revision = "20260615_0016"
down_revision = "20260613_0015"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "knowledge_bases",
        sa.Column("is_public", sa.Boolean(), nullable=False, server_default=sa.text("false"), comment="是否公共知识库"),
    )
    op.create_index("idx_knowledge_bases_public", "knowledge_bases", ["is_public"])
    op.execute("UPDATE knowledge_bases SET is_public = false WHERE is_public IS NULL")


def downgrade() -> None:
    op.drop_index("idx_knowledge_bases_public", table_name="knowledge_bases")
    op.drop_column("knowledge_bases", "is_public")
