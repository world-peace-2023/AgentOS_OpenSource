"""Add user roles and menu permissions.

Revision ID: 20260613_0011
Revises: 20260612_0010
Create Date: 2026-06-13
"""
from alembic import op
import sqlalchemy as sa


revision = "20260613_0011"
down_revision = "20260612_0010"
branch_labels = None
depends_on = None


BASIC_MENU_KEYS = (
    "home",
    "knowledge",
    "file",
    "chat",
    "agent",
    "text2sql",
    "dictionary",
    "config",
    "user",
)


def upgrade() -> None:
    bind = op.get_bind()

    op.add_column(
        "users",
        sa.Column("role", sa.String(length=20), nullable=False, server_default="user", comment="角色: admin/user"),
    )
    op.create_table(
        "user_menu_permissions",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False, comment="权限ID"),
        sa.Column("user_id", sa.Integer(), nullable=False, comment="用户ID"),
        sa.Column("permission_key", sa.String(length=50), nullable=False, comment="菜单/功能权限标识"),
        sa.Column("is_enabled", sa.Boolean(), nullable=False, server_default=sa.true(), comment="是否启用"),
        sa.Column("created_at", sa.TIMESTAMP(), server_default=sa.func.now(), nullable=True, comment="创建时间"),
        sa.Column("updated_at", sa.TIMESTAMP(), server_default=sa.func.now(), nullable=True, comment="更新时间"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ux_user_menu_permissions_user_key",
        "user_menu_permissions",
        ["user_id", "permission_key"],
        unique=True,
    )

    user_count = bind.execute(sa.text("SELECT COUNT(*) FROM users")).scalar() or 0
    if user_count == 0:
        bind.execute(
            sa.text(
                """
                INSERT INTO users (username, email, hashed_password, is_active, role, created_at, updated_at)
                VALUES (:username, :email, :hashed_password, true, 'admin', NOW(), NOW())
                """
            ),
            {
                "username": "admin",
                "email": "admin@example.com",
                "hashed_password": "$2b$12$mhF5wS7AhDm7kuSM/EBsH.OErk9XFxaNqIMsUPAuZJFA0vXdKfWtO",
            },
        )
    else:
        first_user_id = bind.execute(sa.text("SELECT id FROM users ORDER BY id ASC LIMIT 1")).scalar()
        if first_user_id:
            bind.execute(sa.text("UPDATE users SET role = 'admin' WHERE id = :id"), {"id": first_user_id})

    rows = bind.execute(sa.text("SELECT id, role FROM users WHERE is_active = true")).fetchall()
    for user_id, role in rows:
        keys = list(BASIC_MENU_KEYS)
        if role == "admin":
            keys.append("permissions")
        for key in keys:
            bind.execute(
                sa.text(
                    """
                    INSERT INTO user_menu_permissions (user_id, permission_key, is_enabled, created_at, updated_at)
                    VALUES (:user_id, :permission_key, true, NOW(), NOW())
                    ON CONFLICT (user_id, permission_key) DO NOTHING
                    """
                ),
                {"user_id": user_id, "permission_key": key},
            )


def downgrade() -> None:
    op.drop_index("ux_user_menu_permissions_user_key", table_name="user_menu_permissions")
    op.drop_table("user_menu_permissions")
    op.drop_column("users", "role")
