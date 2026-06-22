"""task records and document pipeline fields

Revision ID: 20260612_0002
Revises:
Create Date: 2026-06-12
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "20260612_0002"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("files", sa.Column("md_path", sa.String(length=512), nullable=True, comment="解析后的 Markdown 中间文件路径"))
    op.add_column("files", sa.Column("error_msg", sa.Text(), nullable=True, comment="文件处理失败原因"))
    op.add_column("files", sa.Column("page_count", sa.Integer(), nullable=True, comment="页数"))
    op.add_column("files", sa.Column("chunk_count", sa.Integer(), nullable=True, server_default="0", comment="切片数量"))

    op.add_column("document_chunks", sa.Column("parent_chunk_id", sa.Integer(), nullable=True, comment="父切片ID"))
    op.add_column("document_chunks", sa.Column("chunk_type", sa.String(length=20), nullable=True, server_default="child", comment="切片类型"))
    op.add_column("document_chunks", sa.Column("heading_path", sa.String(length=500), nullable=True, comment="Markdown 标题路径"))
    op.add_column("document_chunks", sa.Column("token_count", sa.Integer(), nullable=True, server_default="0", comment="近似 token 数"))
    op.add_column("document_chunks", sa.Column("milvus_id", sa.String(length=100), nullable=True, comment="Milvus 向量ID"))
    op.add_column("document_chunks", sa.Column("es_doc_id", sa.String(length=100), nullable=True, comment="Elasticsearch 文档ID"))
    op.create_foreign_key(
        "fk_document_chunks_parent_chunk_id",
        "document_chunks",
        "document_chunks",
        ["parent_chunk_id"],
        ["id"],
        ondelete="SET NULL",
    )

    op.create_table(
        "task_records",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False, comment="任务ID"),
        sa.Column("user_id", sa.Integer(), nullable=False, comment="所属用户ID"),
        sa.Column("task_type", sa.String(length=50), nullable=False, comment="任务类型"),
        sa.Column("resource_type", sa.String(length=50), nullable=True, comment="资源类型"),
        sa.Column("resource_id", sa.Integer(), nullable=True, comment="资源ID"),
        sa.Column("file_id", sa.Integer(), nullable=True, comment="关联文件ID"),
        sa.Column("kb_id", sa.Integer(), nullable=True, comment="关联知识库ID"),
        sa.Column("stage", sa.String(length=30), nullable=True, server_default="pending", comment="当前阶段"),
        sa.Column("status", sa.String(length=20), nullable=True, server_default="pending", comment="状态"),
        sa.Column("progress", sa.Integer(), nullable=True, server_default="0", comment="进度百分比"),
        sa.Column("payload", sa.JSON(), nullable=True, comment="任务输入"),
        sa.Column("result", sa.JSON(), nullable=True, comment="任务输出"),
        sa.Column("error_msg", sa.Text(), nullable=True, comment="失败原因"),
        sa.Column("retry_count", sa.Integer(), nullable=True, server_default="0", comment="已重试次数"),
        sa.Column("max_retries", sa.Integer(), nullable=True, server_default="3", comment="最大重试次数"),
        sa.Column("started_at", sa.TIMESTAMP(), nullable=True, comment="开始时间"),
        sa.Column("finished_at", sa.TIMESTAMP(), nullable=True, comment="结束时间"),
        sa.Column("created_at", sa.TIMESTAMP(), nullable=True, server_default=sa.text("CURRENT_TIMESTAMP"), comment="创建时间"),
        sa.Column("updated_at", sa.TIMESTAMP(), nullable=True, server_default=sa.text("CURRENT_TIMESTAMP"), comment="更新时间"),
        sa.ForeignKeyConstraint(["file_id"], ["files.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["kb_id"], ["knowledge_bases.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_task_records_user_status", "task_records", ["user_id", "status"], unique=False)
    op.create_index("ix_task_records_file_id", "task_records", ["file_id"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_task_records_file_id", table_name="task_records")
    op.drop_index("ix_task_records_user_status", table_name="task_records")
    op.drop_table("task_records")
    op.drop_constraint("fk_document_chunks_parent_chunk_id", "document_chunks", type_="foreignkey")
    op.drop_column("document_chunks", "es_doc_id")
    op.drop_column("document_chunks", "milvus_id")
    op.drop_column("document_chunks", "token_count")
    op.drop_column("document_chunks", "heading_path")
    op.drop_column("document_chunks", "chunk_type")
    op.drop_column("document_chunks", "parent_chunk_id")
    op.drop_column("files", "chunk_count")
    op.drop_column("files", "page_count")
    op.drop_column("files", "error_msg")
    op.drop_column("files", "md_path")
