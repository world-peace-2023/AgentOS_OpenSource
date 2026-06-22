"""Restore previous Qwen model configs as non-default options.

Revision ID: 20260612_0009
Revises: 20260612_0008
Create Date: 2026-06-12
"""
from alembic import op


revision = "20260612_0009"
down_revision = "20260612_0008"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        """
        INSERT INTO llm_configs (
            user_id, config_type, provider, model_name, api_key, base_url,
            max_tokens, temperature, timeout, extra_params, is_default,
            is_active, is_deleted
        )
        SELECT
            users.id, 'llm', 'qwen', 'qwen-turbo',
            'YOUR_QWEN_API_KEY',
            'https://dashscope.aliyuncs.com/compatible-mode/v1',
            4096, 0.7, 180, NULL, false, true, false
        FROM users
        WHERE NOT EXISTS (
            SELECT 1 FROM llm_configs
            WHERE llm_configs.user_id = users.id
              AND llm_configs.config_type = 'llm'
              AND llm_configs.provider = 'qwen'
              AND llm_configs.model_name = 'qwen-turbo'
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
            users.id, 'embedding', 'qwen', 'text-embedding-v2',
            'YOUR_QWEN_API_KEY',
            'https://dashscope.aliyuncs.com/compatible-mode/v1',
            4096, 0.7, 180, NULL, false, true, false
        FROM users
        WHERE NOT EXISTS (
            SELECT 1 FROM llm_configs
            WHERE llm_configs.user_id = users.id
              AND llm_configs.config_type = 'embedding'
              AND llm_configs.provider = 'qwen'
              AND llm_configs.model_name = 'text-embedding-v2'
              AND llm_configs.is_deleted = false
        )
        """
    )


def downgrade() -> None:
    op.execute(
        """
        UPDATE llm_configs
        SET is_deleted = true,
            is_active = false,
            is_default = false
        WHERE provider = 'qwen'
          AND model_name IN ('qwen-turbo', 'text-embedding-v2')
          AND is_deleted = false
        """
    )
