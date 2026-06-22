"""Add semantic chunks for Wiki entries.

Revision ID: 20260613_0015
Revises: 20260613_0014
Create Date: 2026-06-13
"""
from alembic import op
import sqlalchemy as sa

try:
    from pgvector.sqlalchemy import Vector
except ImportError:  # pragma: no cover - migration runtime should have pgvector
    Vector = sa.Text


revision = "20260613_0015"
down_revision = "20260613_0014"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS vector")
    op.create_table(
        "wiki_entry_chunks",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("entry_id", sa.Integer(), sa.ForeignKey("wiki_entries.id", ondelete="CASCADE"), nullable=False),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("chunk_index", sa.Integer(), nullable=False),
        sa.Column("heading_path", sa.String(length=500), nullable=True),
        sa.Column("token_count", sa.Integer(), nullable=True, server_default="0"),
        sa.Column("embedding", Vector(), nullable=True),
        sa.Column("embedding_provider", sa.String(length=50), nullable=True),
        sa.Column("embedding_model", sa.String(length=100), nullable=True),
        sa.Column("created_at", sa.TIMESTAMP(), nullable=True, server_default=sa.text("NOW()")),
    )
    op.create_index("idx_wiki_entry_chunks_entry_id", "wiki_entry_chunks", ["entry_id"])
    op.create_index("idx_wiki_entry_chunks_user_id", "wiki_entry_chunks", ["user_id"])


def downgrade() -> None:
    op.drop_index("idx_wiki_entry_chunks_user_id", table_name="wiki_entry_chunks")
    op.drop_index("idx_wiki_entry_chunks_entry_id", table_name="wiki_entry_chunks")
    op.drop_table("wiki_entry_chunks")
