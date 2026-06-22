"""Enable public knowledge bases in the current database.

This script is idempotent. It is useful for local environments where Alembic is
not run immediately after code changes.
"""
from __future__ import annotations

import sys
from pathlib import Path

from sqlalchemy import text

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from db_models.db_models import KnowledgeBase, User
from utils.db import SessionLocal, engine


def ensure_schema() -> None:
    with engine.begin() as conn:
        exists = conn.execute(text("""
            SELECT 1
            FROM information_schema.columns
            WHERE table_name = 'knowledge_bases'
              AND column_name = 'is_public'
        """)).scalar()
        if not exists:
            conn.execute(text("""
                ALTER TABLE knowledge_bases
                ADD COLUMN is_public BOOLEAN NOT NULL DEFAULT FALSE
            """))
        conn.execute(text("""
            CREATE INDEX IF NOT EXISTS idx_knowledge_bases_public
            ON knowledge_bases (is_public)
        """))


def ensure_default_public_kb() -> None:
    db = SessionLocal()
    try:
        admin = db.query(User).filter(User.role == "admin", User.is_active == True).order_by(User.id.asc()).first()
        owner = admin or db.query(User).filter(User.is_active == True).order_by(User.id.asc()).first()
        if not owner:
            print("no_active_user")
            return

        existing = db.query(KnowledgeBase).filter(KnowledgeBase.is_public == True).first()
        if existing:
            print(f"public_kb_exists: {existing.id} {existing.name}")
            return

        kb = KnowledgeBase(
            user_id=owner.id,
            name="公共知识库",
            description="组织级共享知识空间。适合放制度、流程、产品说明、标准话术和团队公共资料。",
            is_public=True,
        )
        db.add(kb)
        db.commit()
        db.refresh(kb)
        print(f"public_kb_created: {kb.id} {kb.name}")
    finally:
        db.close()


def main() -> None:
    ensure_schema()
    ensure_default_public_kb()


if __name__ == "__main__":
    main()
