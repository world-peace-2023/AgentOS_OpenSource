"""
知识库服务
"""
from typing import List, Optional
from sqlalchemy.orm import Session

from core.exceptions import BizException, NotFoundException
from sqlalchemy import func, or_
from db_models.db_models import KnowledgeBase, File
from services.permission_service import PermissionService


class KBService:
    """知识库服务"""

    @staticmethod
    def create_kb(
        db: Session,
        user_id: int,
        name: str,
        description: Optional[str] = None,
        is_public: bool = False,
    ) -> KnowledgeBase:
        """创建知识库"""
        if is_public:
            PermissionService.require_admin(db, user_id)
        kb = KnowledgeBase(
            name=name,
            description=description,
            user_id=user_id,
            is_public=is_public,
        )
        db.add(kb)
        db.commit()
        db.refresh(kb)
        return kb

    @staticmethod
    def list_kbs(db: Session, user_id: int) -> List[dict]:
        """列出用户的所有知识库（包含文档数）"""
        granted_ids = PermissionService.accessible_resource_ids(
            db, user_id, PermissionService.KNOWLEDGE_BASE,
        )
        filters = []
        if not PermissionService.is_admin(db, user_id):
            filters.append(or_(
                KnowledgeBase.user_id == user_id,
                KnowledgeBase.is_public == True,
                KnowledgeBase.id.in_(granted_ids),
            ))
        results = (
            db.query(
                KnowledgeBase,
                func.count(File.id).label("doc_count"),
            )
            .outerjoin(File, KnowledgeBase.id == File.kb_id)
            .filter(*filters)
            .group_by(KnowledgeBase.id)
            .order_by(KnowledgeBase.created_at.desc())
            .all()
        )
        return [
            {
                "id": r.KnowledgeBase.id,
                "name": r.KnowledgeBase.name,
                "description": r.KnowledgeBase.description,
                "user_id": r.KnowledgeBase.user_id,
                "is_owner": r.KnowledgeBase.user_id == user_id,
                "is_public": bool(r.KnowledgeBase.is_public),
                "scope": (
                    "public"
                    if r.KnowledgeBase.is_public
                    else "personal"
                    if r.KnowledgeBase.user_id == user_id
                    else "shared"
                ),
                "created_at": r.KnowledgeBase.created_at.isoformat() if r.KnowledgeBase.created_at else None,
                "doc_count": r.doc_count,
            }
            for r in results
        ]

    @staticmethod
    def get_kb(db: Session, kb_id: int, user_id: int) -> KnowledgeBase:
        """获取知识库详情"""
        PermissionService.require_read(db, user_id, PermissionService.KNOWLEDGE_BASE, kb_id)
        kb = db.query(KnowledgeBase).filter(KnowledgeBase.id == kb_id).first()
        if not kb:
            raise NotFoundException("知识库不存在")
        return kb

    @staticmethod
    def delete_kb(db: Session, kb_id: int, user_id: int) -> None:
        """删除知识库（级联删除文件和向量）"""
        PermissionService.require_owner(db, user_id, PermissionService.KNOWLEDGE_BASE, kb_id)
        kb = KBService.get_kb(db, kb_id, user_id)
        db.delete(kb)
        db.commit()
