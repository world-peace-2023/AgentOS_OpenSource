"""Permission API."""
from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from core.middleware import get_current_user
from core.response import success
from services.permission_service import PermissionService
from utils.db import get_db

router = APIRouter(prefix="/permissions", tags=["权限管理"])


class MenuPermissionUpdateRequest(BaseModel):
    permission_keys: list[str] = Field(default_factory=list, description="启用的菜单/功能权限")


@router.get("/me/menus", summary="当前用户菜单权限")
def get_my_menu_permissions(
    db: Session = Depends(get_db),
    current_user_id: int = Depends(get_current_user),
):
    data = PermissionService.get_menu_permissions(db, current_user_id)
    return success(data=data, msg="获取成功")


@router.get("/admin/menu-definitions", summary="菜单权限定义")
def list_menu_definitions(
    db: Session = Depends(get_db),
    current_user_id: int = Depends(get_current_user),
):
    PermissionService.require_admin(db, current_user_id)
    return success(data=PermissionService.MENU_DEFINITIONS, msg="获取成功")


@router.get("/admin/users/{user_id}/menus", summary="指定用户菜单权限")
def get_user_menu_permissions(
    user_id: int,
    db: Session = Depends(get_db),
    current_user_id: int = Depends(get_current_user),
):
    PermissionService.require_admin(db, current_user_id)
    data = PermissionService.get_menu_permissions(db, user_id)
    return success(data=data, msg="获取成功")


@router.put("/admin/users/{user_id}/menus", summary="更新指定用户菜单权限")
def update_user_menu_permissions(
    user_id: int,
    req: MenuPermissionUpdateRequest,
    db: Session = Depends(get_db),
    current_user_id: int = Depends(get_current_user),
):
    data = PermissionService.set_user_menu_permissions(
        db,
        admin_user_id=current_user_id,
        target_user_id=user_id,
        permission_keys=req.permission_keys,
    )
    return success(data=data, msg="保存成功")


@router.get("/{resource_type}/{resource_id}", summary="资源授权列表")
def list_permissions(
    resource_type: str,
    resource_id: int,
    db: Session = Depends(get_db),
    current_user_id: int = Depends(get_current_user),
):
    items = PermissionService.list_permissions(db, current_user_id, resource_type, resource_id)
    return success(data=items, msg="获取成功")


@router.post("/{resource_type}/{resource_id}", summary="新增或更新资源授权")
def grant_permission(
    resource_type: str,
    resource_id: int,
    grantee_user_id: int,
    permission: str = "read",
    db: Session = Depends(get_db),
    current_user_id: int = Depends(get_current_user),
):
    record = PermissionService.grant(
        db,
        owner_user_id=current_user_id,
        resource_type=resource_type,
        resource_id=resource_id,
        grantee_user_id=grantee_user_id,
        permission=permission,
    )
    return success(
        data={
            "id": record.id,
            "resource_type": record.resource_type,
            "resource_id": record.resource_id,
            "grantee_user_id": record.grantee_user_id,
            "permission": record.permission,
        },
        msg="授权成功",
    )


@router.delete("/{permission_id}", summary="撤销资源授权")
def revoke_permission(
    permission_id: int,
    db: Session = Depends(get_db),
    current_user_id: int = Depends(get_current_user),
):
    PermissionService.revoke(db, current_user_id, permission_id)
    return success(msg="已撤销授权")
