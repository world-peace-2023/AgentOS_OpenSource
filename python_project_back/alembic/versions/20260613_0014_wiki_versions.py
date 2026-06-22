"""Add Wiki entry versions.

Revision ID: 20260613_0014
Revises: 20260613_0013
Create Date: 2026-06-13
"""
from alembic import op
import sqlalchemy as sa


revision = "20260613_0014"
down_revision = "20260613_0013"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "wiki_entry_versions",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True, comment="版本ID"),
        sa.Column("entry_id", sa.Integer(), sa.ForeignKey("wiki_entries.id", ondelete="CASCADE"), nullable=False, comment="Wiki条目ID"),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True, comment="操作用户ID"),
        sa.Column("version_no", sa.Integer(), nullable=False, comment="版本号"),
        sa.Column("title", sa.String(length=200), nullable=False, comment="标题快照"),
        sa.Column("summary", sa.String(length=500), nullable=True, comment="摘要快照"),
        sa.Column("content", sa.Text(), nullable=False, comment="正文快照"),
        sa.Column("tags", sa.JSON(), nullable=True, comment="标签快照"),
        sa.Column("status", sa.String(length=20), nullable=False, comment="状态快照"),
        sa.Column("change_note", sa.String(length=500), nullable=True, comment="变更说明"),
        sa.Column("created_at", sa.TIMESTAMP(), server_default=sa.func.now(), nullable=True, comment="创建时间"),
    )
    op.create_index("idx_wiki_entry_versions_entry_id", "wiki_entry_versions", ["entry_id"])
    op.create_index("idx_wiki_entry_versions_version_no", "wiki_entry_versions", ["entry_id", "version_no"])


def downgrade() -> None:
    op.drop_index("idx_wiki_entry_versions_version_no", table_name="wiki_entry_versions")
    op.drop_index("idx_wiki_entry_versions_entry_id", table_name="wiki_entry_versions")
    op.drop_table("wiki_entry_versions")
