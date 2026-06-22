"""feedbacks

Revision ID: 20260612_0004
Revises: 20260612_0003
Create Date: 2026-06-12
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "20260612_0004"
down_revision: Union[str, None] = "20260612_0003"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "feedbacks",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False, comment="反馈ID"),
        sa.Column("user_id", sa.Integer(), nullable=False, comment="用户ID"),
        sa.Column("conversation_id", sa.Integer(), nullable=True, comment="会话ID"),
        sa.Column("message_id", sa.Integer(), nullable=True, comment="消息ID"),
        sa.Column("run_id", sa.Integer(), nullable=True, comment="运行ID"),
        sa.Column("rating", sa.Integer(), nullable=True, comment="评分"),
        sa.Column("correct_intent", sa.String(length=50), nullable=True, comment="正确意图"),
        sa.Column("corrected_answer", sa.Text(), nullable=True, comment="正确答案"),
        sa.Column("reason", sa.Text(), nullable=True, comment="错误原因"),
        sa.Column("feedback_metadata", sa.JSON(), nullable=True, comment="扩展元数据"),
        sa.Column("created_at", sa.TIMESTAMP(), nullable=True, server_default=sa.text("CURRENT_TIMESTAMP"), comment="创建时间"),
        sa.ForeignKeyConstraint(["conversation_id"], ["conversations.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["message_id"], ["messages.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["run_id"], ["workflow_executions.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_feedbacks_user_rating", "feedbacks", ["user_id", "rating"], unique=False)
    op.create_index("ix_feedbacks_conversation", "feedbacks", ["conversation_id"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_feedbacks_conversation", table_name="feedbacks")
    op.drop_index("ix_feedbacks_user_rating", table_name="feedbacks")
    op.drop_table("feedbacks")
