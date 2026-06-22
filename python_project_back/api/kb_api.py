"""
知识库 API
"""
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from typing import Optional

from utils.db import get_db
from core.middleware import get_current_user
from core.response import success, fail
from db_models.schemas import KnowledgeBaseCreateRequest
from services.kb_service import KBService
from services.permission_service import PermissionService

router = APIRouter(prefix="/kb", tags=["知识库"])


@router.post("", summary="创建知识库")
def create_kb(
    req: KnowledgeBaseCreateRequest,
    db: Session = Depends(get_db),
    current_user_id: int = Depends(get_current_user),
):
    """创建知识库"""
    PermissionService.require_menu(db, current_user_id, "knowledge")
    kb = KBService.create_kb(db, current_user_id, req.name, req.description, req.is_public)
    return success(
        data={"id": kb.id, "name": kb.name, "description": kb.description, "is_public": kb.is_public},
        msg="创建成功",
    )


@router.get("", summary="知识库列表")
def list_kbs(
    db: Session = Depends(get_db),
    current_user_id: int = Depends(get_current_user),
):
    """获取当前用户的知识库列表"""
    PermissionService.require_menu(db, current_user_id, "knowledge")
    kbs = KBService.list_kbs(db, current_user_id)
    return success(data=kbs, msg="获取成功")


@router.get("/{kb_id}", summary="知识库详情")
def get_kb(
    kb_id: int,
    db: Session = Depends(get_db),
    current_user_id: int = Depends(get_current_user),
):
    """获取知识库详情"""
    PermissionService.require_menu(db, current_user_id, "knowledge")
    kb = KBService.get_kb(db, kb_id, current_user_id)
    return success(
        data={
            "id": kb.id,
            "name": kb.name,
            "description": kb.description,
            "is_public": kb.is_public,
            "files_count": len(kb.files) if kb.files else 0,
            "created_at": kb.created_at.isoformat() if kb.created_at else None,
        },
        msg="获取成功",
    )


@router.delete("/{kb_id}", summary="删除知识库")
def delete_kb(
    kb_id: int,
    db: Session = Depends(get_db),
    current_user_id: int = Depends(get_current_user),
):
    """删除知识库（级联删除关联文件和向量）"""
    PermissionService.require_menu(db, current_user_id, "knowledge")
    KBService.delete_kb(db, kb_id, current_user_id)
    return success(msg="删除成功")
