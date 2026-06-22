"""
用户模块 API
包含：注册、登录、获取当前用户信息、修改密码等
"""
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from utils.db import get_db
from services.user_service import UserService
from db_models.schemas import (
    UserRegisterRequest,
    UserLoginRequest,
    UserLoginResponse,
    UserInfoResponse,
    ChangePasswordRequest,
    BaseResponse,
)
from core.response import success, fail
from core.middleware import get_current_user
from core.exceptions import ValidationException
from services.permission_service import PermissionService

router = APIRouter(prefix="", tags=["用户模块"])


@router.post(
    "/register",
    summary="用户注册",
    response_model=BaseResponse,
)
def register(req: UserRegisterRequest, db: Session = Depends(get_db)):
    """
    用户注册接口
    - 用户名 3-50 位
    - 密码至少 6 位
    - 邮箱格式需合法
    - 手机号需为 11 位大陆手机号
    """
    user = UserService.register_user(db, req)
    return success(
        data={"user_id": user.id, "username": user.username},
        msg="注册成功",
    )


@router.post(
    "/login",
    summary="用户登录",
    response_model=BaseResponse,
)
def login(req: UserLoginRequest, db: Session = Depends(get_db)):
    """
    用户登录接口
    - 支持用户名 / 邮箱 / 手机号 任意一种登录
    - 登录成功返回 JWT Token
    """
    result = UserService.login_user(db, req)
    return success(
        data=result,
        msg="登录成功",
    )


@router.get(
    "/user/info",
    summary="获取当前用户信息",
    response_model=BaseResponse,
)
def get_current_user_info(
    db: Session = Depends(get_db),
    current_user_id: int = Depends(get_current_user),
):
    """
    获取当前登录用户详细信息
    需要携带有效的 JWT Token
    """
    user = UserService.get_user_by_id(db, current_user_id)
    return success(
        data={
            "id": user.id,
            "username": user.username,
            "email": user.email,
            "phone": user.phone,
            "is_active": user.is_active,
            "role": user.role,
            "is_admin": user.role == PermissionService.ADMIN_ROLE,
            "created_at": user.created_at.isoformat() if user.created_at else None,
        },
        msg="获取成功",
    )


@router.get("/user/list", summary="用户列表", response_model=BaseResponse)
def list_users(
    db: Session = Depends(get_db),
    current_user_id: int = Depends(get_current_user),
):
    """获取可授权的用户列表。"""
    current_user = UserService.get_user_by_id(db, current_user_id)
    users = UserService.list_active_users(db)
    if current_user.role != PermissionService.ADMIN_ROLE:
        users = [user for user in users if user["id"] != current_user_id]
    return success(data=users, msg="获取成功")


@router.post(
    "/user/change-password",
    summary="修改密码",
    response_model=BaseResponse,
)
def change_password(
    req: ChangePasswordRequest,
    db: Session = Depends(get_db),
    current_user_id: int = Depends(get_current_user),
):
    """
    修改当前用户密码
    - 需验证原密码
    - 新密码至少 6 位
    """
    UserService.change_password(db, current_user_id, req.old_password, req.new_password)
    return success(msg="密码修改成功")
