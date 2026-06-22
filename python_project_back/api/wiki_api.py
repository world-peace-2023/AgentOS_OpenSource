"""Wiki API."""
from typing import Optional

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from core.middleware import get_current_user
from core.response import success
from db_models.schemas import WikiCategoryCreateRequest, WikiEntryCreateRequest, WikiEntryUpdateRequest
from services.permission_service import PermissionService
from services.wiki_service import WikiService
from utils.db import get_db

router = APIRouter(prefix="/wiki", tags=["Wiki"])


@router.get("/categories", summary="Wiki 鍒嗙被鍒楄〃")
def list_categories(
    db: Session = Depends(get_db),
    current_user_id: int = Depends(get_current_user),
):
    PermissionService.require_menu(db, current_user_id, "wiki")
    return success(data=WikiService.list_categories(db, current_user_id), msg="鑾峰彇鎴愬姛")


@router.post("/categories", summary="鍒涘缓 Wiki 鍒嗙被")
def create_category(
    req: WikiCategoryCreateRequest,
    db: Session = Depends(get_db),
    current_user_id: int = Depends(get_current_user),
):
    PermissionService.require_menu(db, current_user_id, "wiki")
    item = WikiService.create_category(db, current_user_id, req)
    return success(data=WikiService.category_to_dict(item), msg="鍒涘缓鎴愬姛")


@router.get("/entries", summary="Wiki 鏉＄洰鍒楄〃")
def list_entries(
    keyword: Optional[str] = None,
    category_id: Optional[int] = None,
    status: Optional[str] = None,
    page: int = 1,
    page_size: int = 20,
    db: Session = Depends(get_db),
    current_user_id: int = Depends(get_current_user),
):
    PermissionService.require_menu(db, current_user_id, "wiki")
    result = WikiService.list_entries(
        db,
        current_user_id,
        keyword=keyword,
        category_id=category_id,
        status=status,
        page=page,
        page_size=page_size,
    )
    return success(data=result, msg="鑾峰彇鎴愬姛")


@router.post("/entries", summary="鍒涘缓 Wiki 鏉＄洰")
def create_entry(
    req: WikiEntryCreateRequest,
    db: Session = Depends(get_db),
    current_user_id: int = Depends(get_current_user),
):
    PermissionService.require_menu(db, current_user_id, "wiki")
    item = WikiService.create_entry(db, current_user_id, req)
    return success(data=WikiService.entry_to_dict(item, is_owner=True), msg="鍒涘缓鎴愬姛")


@router.get("/entries/{entry_id}", summary="Wiki 鏉＄洰璇︽儏")
def get_entry(
    entry_id: int,
    db: Session = Depends(get_db),
    current_user_id: int = Depends(get_current_user),
):
    PermissionService.require_menu(db, current_user_id, "wiki")
    item = WikiService.get_entry(db, current_user_id, entry_id)
    return success(data=WikiService.entry_to_dict(item, is_owner=item.user_id == current_user_id), msg="鑾峰彇鎴愬姛")


@router.put("/entries/{entry_id}", summary="鏇存柊 Wiki 鏉＄洰")
def update_entry(
    entry_id: int,
    req: WikiEntryUpdateRequest,
    db: Session = Depends(get_db),
    current_user_id: int = Depends(get_current_user),
):
    PermissionService.require_menu(db, current_user_id, "wiki")
    item = WikiService.update_entry(db, current_user_id, entry_id, req)
    return success(data=WikiService.entry_to_dict(item, is_owner=item.user_id == current_user_id), msg="鏇存柊鎴愬姛")



@router.get("/entries/{entry_id}/versions", summary="Wiki 历史版本")
def list_versions(
    entry_id: int,
    db: Session = Depends(get_db),
    current_user_id: int = Depends(get_current_user),
):
    PermissionService.require_menu(db, current_user_id, "wiki")
    return success(data=WikiService.list_versions(db, current_user_id, entry_id), msg="获取成功")


@router.post("/entries/{entry_id}/versions/{version_id}/restore", summary="恢复 Wiki 历史版本")
def restore_version(
    entry_id: int,
    version_id: int,
    db: Session = Depends(get_db),
    current_user_id: int = Depends(get_current_user),
):
    PermissionService.require_menu(db, current_user_id, "wiki")
    item = WikiService.restore_version(db, current_user_id, entry_id, version_id)
    return success(data=WikiService.entry_to_dict(item, is_owner=item.user_id == current_user_id), msg="恢复成功")


@router.post("/entries/{entry_id}/reindex", summary="重建 Wiki 语义索引")
def rebuild_entry_index(
    entry_id: int,
    db: Session = Depends(get_db),
    current_user_id: int = Depends(get_current_user),
):
    PermissionService.require_menu(db, current_user_id, "wiki")
    item = WikiService.get_entry(db, current_user_id, entry_id)
    indexed = WikiService.rebuild_entry_index(db, current_user_id, item)
    return success(data={"indexed": indexed}, msg="重建完成" if indexed else "已保存，暂未生成语义索引")


@router.delete("/entries/{entry_id}", summary="鍒犻櫎 Wiki 鏉＄洰")
def delete_entry(
    entry_id: int,
    db: Session = Depends(get_db),
    current_user_id: int = Depends(get_current_user),
):
    PermissionService.require_menu(db, current_user_id, "wiki")
    WikiService.delete_entry(db, current_user_id, entry_id)
    return success(msg="鍒犻櫎鎴愬姛")
