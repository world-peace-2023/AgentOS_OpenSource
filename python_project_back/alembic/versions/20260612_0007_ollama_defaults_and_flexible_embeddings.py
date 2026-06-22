"""Switch defaults to Ollama and allow flexible embedding dimensions.

Revision ID: 20260612_0007
Revises: 20260612_0006
Create Date: 2026-06-12
"""
from alembic import op


revision = "20260612_0007"
down_revision = "20260612_0006"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("UPDATE document_chunks SET embedding = NULL")
    op.execute("ALTER TABLE document_chunks ALTER COLUMN embedding TYPE vector")
    op.execute(
        """
        UPDATE llm_configs
        SET is_default = false
        WHERE config_type = 'llm'
          AND is_deleted = false
        """
    )
    op.execute(
        """
        INSERT INTO llm_configs (
            user_id, config_type, provider, model_name, api_key, base_url,
            max_tokens, temperature, timeout, extra_params, is_default,
            is_active, is_deleted
        )
        SELECT
            users.id, 'llm', 'ollama', 'qwen2:7b-32k', 'sk-no-key-required',
            'http://localhost:11434/v1', 4096, 0.7, 180, NULL, true, true, false
        FROM users
        WHERE NOT EXISTS (
            SELECT 1 FROM llm_configs
            WHERE llm_configs.user_id = users.id
              AND llm_configs.config_type = 'llm'
              AND llm_configs.provider = 'ollama'
              AND llm_configs.model_name = 'qwen2:7b-32k'
              AND llm_configs.is_deleted = false
        )
        """
    )
    op.execute(
        """
        INSERT INTO llm_configs (
            user_id, config_type, provider, model_name, api_key, base_url,
            max_tokens, temperature, timeout, extra_params, is_default,
            is_active, is_deleted
        )
        SELECT
            users.id, 'embedding', 'ollama', 'bge-m3:latest', 'sk-no-key-required',
            'http://localhost:11434/v1', 4096, 0.7, 180, NULL, true, true, false
        FROM users
        WHERE NOT EXISTS (
            SELECT 1 FROM llm_configs
            WHERE llm_configs.user_id = users.id
              AND llm_configs.config_type = 'embedding'
              AND llm_configs.provider = 'ollama'
              AND llm_configs.model_name = 'bge-m3:latest'
              AND llm_configs.is_deleted = false
        )
        """
    )
    op.execute(
        """
        UPDATE llm_configs
        SET is_default = false
        WHERE config_type = 'embedding'
          AND is_deleted = false
        """
    )
    op.execute(
        """
        UPDATE llm_configs
        SET is_default = true,
            is_active = true
        WHERE provider = 'ollama'
          AND model_name = 'qwen2:7b-32k'
          AND config_type = 'llm'
          AND is_deleted = false
        """
    )
    op.execute(
        """
        UPDATE llm_configs
        SET is_default = true,
            is_active = true
        WHERE provider = 'ollama'
          AND model_name = 'bge-m3:latest'
          AND config_type = 'embedding'
          AND is_deleted = false
        """
    )


def downgrade() -> None:
    op.execute("UPDATE document_chunks SET embedding = NULL")
    op.execute("ALTER TABLE document_chunks ALTER COLUMN embedding TYPE vector(1536)")
