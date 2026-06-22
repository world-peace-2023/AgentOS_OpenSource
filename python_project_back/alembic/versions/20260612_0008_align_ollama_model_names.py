"""Align Ollama model names with locally installed models.

Revision ID: 20260612_0008
Revises: 20260612_0007
Create Date: 2026-06-12
"""
from alembic import op


revision = "20260612_0008"
down_revision = "20260612_0007"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        """
        UPDATE llm_configs
        SET model_name = 'qwen2:7b-32k'
        WHERE provider = 'ollama'
          AND config_type = 'llm'
          AND model_name = 'qwen2.5:7b'
          AND is_deleted = false
        """
    )
    op.execute(
        """
        UPDATE llm_configs
        SET model_name = 'bge-m3:latest'
        WHERE provider = 'ollama'
          AND config_type = 'embedding'
          AND model_name = 'bge-m3'
          AND is_deleted = false
        """
    )


def downgrade() -> None:
    op.execute(
        """
        UPDATE llm_configs
        SET model_name = 'qwen2.5:7b'
        WHERE provider = 'ollama'
          AND config_type = 'llm'
          AND model_name = 'qwen2:7b-32k'
          AND is_deleted = false
        """
    )
    op.execute(
        """
        UPDATE llm_configs
        SET model_name = 'bge-m3'
        WHERE provider = 'ollama'
          AND config_type = 'embedding'
          AND model_name = 'bge-m3:latest'
          AND is_deleted = false
        """
    )
