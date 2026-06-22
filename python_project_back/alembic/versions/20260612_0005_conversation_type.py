"""conversation type

Revision ID: 20260612_0005
Revises: 20260612_0004
Create Date: 2026-06-12
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "20260612_0005"
down_revision: Union[str, None] = "20260612_0004"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "conversations",
        sa.Column(
            "conversation_type",
            sa.String(length=20),
            nullable=False,
            server_default="agent",
            comment="会话类型: chat/agent/rag",
        ),
    )
    op.create_index(
        "ix_conversations_user_type_created",
        "conversations",
        ["user_id", "conversation_type", "created_at"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("ix_conversations_user_type_created", table_name="conversations")
    op.drop_column("conversations", "conversation_type")
