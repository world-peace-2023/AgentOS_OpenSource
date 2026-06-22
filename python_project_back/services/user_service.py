"""
用户业务逻辑层
处理注册、登录、用户信息查询等操作
"""
from sqlalchemy.orm import Session
from sqlalchemy import or_

from db_models.db_models import User
from db_models.schemas import UserRegisterRequest, UserLoginRequest
from core.security import get_password_hash, verify_password, create_access_token
from core.exceptions import (
    DuplicateException,
    AuthException,
    ValidationException,
    NotFoundException,
)


class UserService:
    """用户服务类"""

    @staticmethod
    def register_user(db: Session, req: UserRegisterRequest) -> User:
        """
        用户注册
        :param db: 数据库会话
        :param req: 注册请求
        :return: 新创建的用户对象
        :raises DuplicateException: 用户名/邮箱/手机号已存在
        """
        # 1. 检查用户名是否已存在
        if db.query(User).filter(User.username == req.username).first():
            raise DuplicateException("用户名已被注册")

        # 2. 检查邮箱是否已存在
        if db.query(User).filter(User.email == req.email).first():
            raise DuplicateException("邮箱已被注册")

        # 3. 检查手机号是否已存在
        if db.query(User).filter(User.phone == req.phone).first():
            raise DuplicateException("手机号已被注册")

        # 4. 密码加密
        hashed_pwd = get_password_hash(req.password)

        # 5. 创建用户
        new_user = User(
            username=req.username,
            phone=req.phone,
            email=req.email,
            hashed_password=hashed_pwd,
            is_active=True,
        )
        db.add(new_user)
        db.commit()
        db.refresh(new_user)
        return new_user

    @staticmethod
    def login_user(db: Session, req: UserLoginRequest) -> dict:
        """
        用户登录：支持用户名 / 邮箱 / 手机号 + 密码
        :param db: 数据库会话
        :param req: 登录请求
        :return: 包含 Token 和用户信息的字典
        :raises AuthException: 用户不存在或密码错误
        """
        # 1. 查找用户（支持用户名、邮箱、手机号登录）
        user = (
            db.query(User)
            .filter(
                or_(
                    User.username == req.username,
                    User.email == req.username,
                    User.phone == req.username,
                )
            )
            .first()
        )

        if not user:
            raise AuthException("用户不存在")

        if not user.is_active:
            raise AuthException("账号已被禁用")

        # 2. 校验密码
        if not verify_password(req.password, user.hashed_password):
            raise AuthException("密码错误")

        # 3. 生成 JWT Token
        token = create_access_token(user.id)

        return {
            "access_token": token,
            "token_type": "bearer",
            "user_id": user.id,
            "username": user.username,
            "email": user.email,
            "phone": user.phone,
            "role": user.role,
        }

    @staticmethod
    def get_user_by_id(db: Session, user_id: int) -> User:
        """
        根据 ID 获取用户信息
        :param db: 数据库会话
        :param user_id: 用户 ID
        :return: 用户对象
        :raises NotFoundException: 用户不存在
        """
        user = db.query(User).filter(User.id == user_id).first()
        if not user:
            raise NotFoundException("用户不存在")
        return user

    @staticmethod
    def list_active_users(db: Session) -> list:
        """List active users for permission assignment."""
        users = db.query(User).filter(User.is_active == True).order_by(User.created_at.desc()).all()
        return [
            {
                "id": user.id,
                "username": user.username,
                "email": user.email,
                "phone": user.phone,
                "role": user.role,
                "is_active": user.is_active,
            }
            for user in users
        ]

    @staticmethod
    def update_user(db: Session, user_id: int, **kwargs) -> User:
        """
        更新用户信息
        :param db: 数据库会话
        :param user_id: 用户 ID
        :param kwargs: 要更新的字段
        :return: 更新后的用户对象
        """
        user = UserService.get_user_by_id(db, user_id)

        # 不允许直接修改密码（需走专门的修改密码流程）
        kwargs.pop("password", None)
        kwargs.pop("hashed_password", None)

        for key, value in kwargs.items():
            if hasattr(user, key):
                setattr(user, key, value)

        db.commit()
        db.refresh(user)
        return user

    @staticmethod
    def change_password(db: Session, user_id: int, old_password: str, new_password: str) -> None:
        """
        修改密码
        :param db: 数据库会话
        :param user_id: 用户 ID
        :param old_password: 原密码
        :param new_password: 新密码
        :raises AuthException: 原密码错误
        :raises ValidationException: 新密码不合规
        """
        if len(new_password) < 6:
            raise ValidationException("新密码至少6位")

        user = UserService.get_user_by_id(db, user_id)

        if not verify_password(old_password, user.hashed_password):
            raise AuthException("原密码错误")

        user.hashed_password = get_password_hash(new_password)
        db.commit()
