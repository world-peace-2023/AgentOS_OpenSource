"""Add Wiki module.

Revision ID: 20260613_0013
Revises: 20260613_0012
Create Date: 2026-06-13
"""
from alembic import op
import sqlalchemy as sa


revision = "20260613_0013"
down_revision = "20260613_0012"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "wiki_categories",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("description", sa.String(length=500), nullable=True),
        sa.Column("sort_order", sa.Integer(), nullable=True, server_default="0"),
        sa.Column("is_deleted", sa.Boolean(), nullable=True, server_default=sa.false()),
        sa.Column("created_at", sa.TIMESTAMP(), nullable=True, server_default=sa.text("NOW()")),
        sa.Column("updated_at", sa.TIMESTAMP(), nullable=True, server_default=sa.text("NOW()")),
    )
    op.create_index("ix_wiki_categories_user_id", "wiki_categories", ["user_id"])

    op.create_table(
        "wiki_entries",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("category_id", sa.Integer(), sa.ForeignKey("wiki_categories.id", ondelete="SET NULL"), nullable=True),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("summary", sa.String(length=500), nullable=True),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("tags", sa.JSON(), nullable=True),
        sa.Column("status", sa.String(length=20), nullable=True, server_default="published"),
        sa.Column("is_deleted", sa.Boolean(), nullable=True, server_default=sa.false()),
        sa.Column("created_at", sa.TIMESTAMP(), nullable=True, server_default=sa.text("NOW()")),
        sa.Column("updated_at", sa.TIMESTAMP(), nullable=True, server_default=sa.text("NOW()")),
    )
    op.create_index("ix_wiki_entries_user_id", "wiki_entries", ["user_id"])
    op.create_index("ix_wiki_entries_category_id", "wiki_entries", ["category_id"])
    op.create_index("ix_wiki_entries_status", "wiki_entries", ["status"])

    bind = op.get_bind()
    admin_rows = bind.execute(sa.text("SELECT id FROM users WHERE role = 'admin'")).fetchall()
    for row in admin_rows:
        bind.execute(
            sa.text(
                """
                INSERT INTO user_menu_permissions (user_id, permission_key, is_enabled, created_at, updated_at)
                VALUES (:user_id, 'wiki', true, NOW(), NOW())
                ON CONFLICT (user_id, permission_key)
                DO UPDATE SET is_enabled = true, updated_at = NOW()
                """
            ),
            {"user_id": row.id},
        )


def downgrade() -> None:
    op.drop_index("ix_wiki_entries_status", table_name="wiki_entries")
    op.drop_index("ix_wiki_entries_category_id", table_name="wiki_entries")
    op.drop_index("ix_wiki_entries_user_id", table_name="wiki_entries")
    op.drop_table("wiki_entries")
    op.drop_index("ix_wiki_categories_user_id", table_name="wiki_categories")
    op.drop_table("wiki_categories")
