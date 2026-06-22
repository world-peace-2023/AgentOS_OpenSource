"""Promote admin username and seed default configs.

Revision ID: 20260613_0012
Revises: 20260613_0011
Create Date: 2026-06-13
"""
from alembic import op
import sqlalchemy as sa


revision = "20260613_0012"
down_revision = "20260613_0011"
branch_labels = None
depends_on = None


MENU_KEYS = (
    "home",
    "knowledge",
    "file",
    "chat",
    "agent",
    "text2sql",
    "dictionary",
    "config",
    "permissions",
    "user",
)


def upgrade() -> None:
    bind = op.get_bind()
    admin_id = bind.execute(sa.text("SELECT id FROM users WHERE username = 'admin' LIMIT 1")).scalar()
    if not admin_id:
        return

    bind.execute(sa.text("UPDATE users SET role = 'admin', is_active = true WHERE id = :id"), {"id": admin_id})
    for key in MENU_KEYS:
        bind.execute(
            sa.text(
                """
                INSERT INTO user_menu_permissions (user_id, permission_key, is_enabled, created_at, updated_at)
                VALUES (:user_id, :permission_key, true, NOW(), NOW())
                ON CONFLICT (user_id, permission_key)
                DO UPDATE SET is_enabled = true, updated_at = NOW()
                """
            ),
            {"user_id": admin_id, "permission_key": key},
        )

    for config_type, model_name in (("llm", "qwen2:7b-32k"), ("embedding", "bge-m3:latest")):
        exists = bind.execute(
            sa.text(
                """
                SELECT id FROM llm_configs
                WHERE user_id = :user_id
                  AND config_type = :config_type
                  AND provider = 'ollama'
                  AND model_name = :model_name
                  AND is_deleted = false
                LIMIT 1
                """
            ),
            {"user_id": admin_id, "config_type": config_type, "model_name": model_name},
        ).scalar()
        if not exists:
            bind.execute(
                sa.text(
                    """
                    INSERT INTO llm_configs (
                        user_id, config_type, provider, model_name, api_key, base_url,
                        max_tokens, temperature, timeout, extra_params,
                        is_default, is_active, is_deleted, created_at, updated_at
                    )
                    VALUES (
                        :user_id, :config_type, 'ollama', :model_name, 'sk-no-key-required',
                        'http://localhost:11434/v1', 4096, 0.7, 180, NULL,
                        true, true, false, NOW(), NOW()
                    )
                    """
                ),
                {"user_id": admin_id, "config_type": config_type, "model_name": model_name},
            )

        bind.execute(
            sa.text(
                """
                UPDATE llm_configs
                SET is_default = false
                WHERE user_id = :user_id
                  AND config_type = :config_type
                  AND is_deleted = false
                """
            ),
            {"user_id": admin_id, "config_type": config_type},
        )
        bind.execute(
            sa.text(
                """
                UPDATE llm_configs
                SET is_default = true,
                    is_active = true,
                    updated_at = NOW()
                WHERE user_id = :user_id
                  AND config_type = :config_type
                  AND provider = 'ollama'
                  AND model_name = :model_name
                  AND is_deleted = false
                """
            ),
            {"user_id": admin_id, "config_type": config_type, "model_name": model_name},
        )


def downgrade() -> None:
    pass
