"""Permission service for resources, roles, and feature menus."""
from typing import Dict, List

from sqlalchemy.orm import Session

from core.exceptions import BizException, ForbiddenException, NotFoundException
from db_models.db_models import DataSource, KnowledgeBase, ResourcePermission, User, UserMenuPermission, WikiEntry


class PermissionService:
    """Manage read access for resources and menu/function permissions."""

    KNOWLEDGE_BASE = "knowledge_base"
    DATA_SOURCE = "data_source"
    WIKI_ENTRY = "wiki_entry"
    VALID_RESOURCE_TYPES = {KNOWLEDGE_BASE, DATA_SOURCE, WIKI_ENTRY}

    ADMIN_ROLE = "admin"
    USER_ROLE = "user"

    MENU_DEFINITIONS = [
        {"key": "home", "label": "首页", "path": "/home", "group": "workspace"},
        {"key": "knowledge", "label": "知识库", "path": "/home/knowledge", "group": "workspace"},
        {"key": "file", "label": "文件管理", "path": "/home/file", "group": "workspace"},
        {"key": "chat", "label": "智能对话", "path": "/home/chat", "group": "workspace"},
        {"key": "agent", "label": "智能问答", "path": "/home/agent", "group": "workspace"},
        {"key": "text2sql", "label": "智能问数", "path": "/home/text2sql", "group": "workspace"},
        {"key": "wiki", "label": "Wiki 知识", "path": "/home/wiki", "group": "workspace"},
        {"key": "dictionary", "label": "数据字典", "path": "/home/dictionary", "group": "governance"},
        {"key": "config", "label": "模型配置", "path": "/home/config", "group": "governance"},
        {"key": "permissions", "label": "权限管理", "path": "/home/permissions", "group": "governance"},
        {"key": "user", "label": "个人中心", "path": "/home/user", "group": "account"},
    ]
    BASIC_MENU_KEYS = [
        "home",
        "knowledge",
        "file",
        "chat",
        "agent",
        "text2sql",
        "wiki",
        "dictionary",
        "config",
        "user",
    ]
    ADMIN_ONLY_KEYS = {"permissions"}

    @staticmethod
    def valid_menu_keys() -> List[str]:
        return [item["key"] for item in PermissionService.MENU_DEFINITIONS]

    @staticmethod
    def get_user(db: Session, user_id: int) -> User:
        user = db.query(User).filter(User.id == user_id, User.is_active == True).first()
        if not user:
            raise NotFoundException("用户不存在或已被禁用")
        return user

    @staticmethod
    def is_admin(db: Session, user_id: int) -> bool:
        user = db.query(User).filter(User.id == user_id, User.is_active == True).first()
        return bool(user and user.role == PermissionService.ADMIN_ROLE)

    @staticmethod
    def require_admin(db: Session, user_id: int) -> None:
        if not PermissionService.is_admin(db, user_id):
            raise ForbiddenException("需要管理员权限")

    @staticmethod
    def _default_permissions_for_role(role: str) -> Dict[str, bool]:
        valid_keys = PermissionService.valid_menu_keys()
        if role == PermissionService.ADMIN_ROLE:
            return {key: True for key in valid_keys}
        return {key: key in PermissionService.BASIC_MENU_KEYS for key in valid_keys}

    @staticmethod
    def get_menu_permissions(db: Session, user_id: int) -> dict:
        user = PermissionService.get_user(db, user_id)
        default_permissions = PermissionService._default_permissions_for_role(user.role)
        rows = db.query(UserMenuPermission).filter(UserMenuPermission.user_id == user_id).all()
        explicit = {row.permission_key: bool(row.is_enabled) for row in rows}
        permissions = {**default_permissions, **explicit}

        if user.role == PermissionService.ADMIN_ROLE:
            permissions = {key: True for key in PermissionService.valid_menu_keys()}
        else:
            for key in PermissionService.ADMIN_ONLY_KEYS:
                permissions[key] = False

        menus = [{**item, "enabled": bool(permissions.get(item["key"], False))} for item in PermissionService.MENU_DEFINITIONS]
        return {
            "role": user.role,
            "is_admin": user.role == PermissionService.ADMIN_ROLE,
            "permissions": permissions,
            "menus": menus,
        }

    @staticmethod
    def can_access_menu(db: Session, user_id: int, permission_key: str) -> bool:
        if permission_key not in PermissionService.valid_menu_keys():
            raise BizException("不支持的权限标识")
        data = PermissionService.get_menu_permissions(db, user_id)
        return bool(data["permissions"].get(permission_key))

    @staticmethod
    def require_menu(db: Session, user_id: int, permission_key: str) -> None:
        if not PermissionService.can_access_menu(db, user_id, permission_key):
            raise ForbiddenException("当前账号没有访问该功能的权限")

    @staticmethod
    def set_user_menu_permissions(
        db: Session,
        admin_user_id: int,
        target_user_id: int,
        permission_keys: List[str],
    ) -> dict:
        PermissionService.require_admin(db, admin_user_id)
        target = PermissionService.get_user(db, target_user_id)
        valid_keys = set(PermissionService.valid_menu_keys())
        unknown_keys = sorted(set(permission_keys) - valid_keys)
        if unknown_keys:
            raise BizException(f"不支持的权限标识：{', '.join(unknown_keys)}")

        enabled_keys = set(permission_keys)
        if target.role == PermissionService.ADMIN_ROLE:
            enabled_keys = valid_keys
        else:
            enabled_keys -= PermissionService.ADMIN_ONLY_KEYS

        existing = {
            row.permission_key: row
            for row in db.query(UserMenuPermission).filter(UserMenuPermission.user_id == target_user_id).all()
        }
        for key in valid_keys:
            row = existing.get(key)
            enabled = key in enabled_keys
            if row:
                row.is_enabled = enabled
            else:
                db.add(UserMenuPermission(user_id=target_user_id, permission_key=key, is_enabled=enabled))
        db.commit()
        return PermissionService.get_menu_permissions(db, target_user_id)

    @staticmethod
    def _validate_resource_type(resource_type: str) -> None:
        if resource_type not in PermissionService.VALID_RESOURCE_TYPES:
            raise BizException("不支持的资源类型")

    @staticmethod
    def _resource_model(resource_type: str):
        PermissionService._validate_resource_type(resource_type)
        if resource_type == PermissionService.KNOWLEDGE_BASE:
            return KnowledgeBase
        if resource_type == PermissionService.DATA_SOURCE:
            return DataSource
        return WikiEntry

    @staticmethod
    def get_resource_owner(db: Session, resource_type: str, resource_id: int) -> int:
        model = PermissionService._resource_model(resource_type)
        resource = db.query(model).filter(model.id == resource_id).first()
        if not resource:
            raise NotFoundException("资源不存在")
        return resource.user_id

    @staticmethod
    def can_read(db: Session, user_id: int, resource_type: str, resource_id: int) -> bool:
        if PermissionService.is_admin(db, user_id):
            return True
        if resource_type == PermissionService.KNOWLEDGE_BASE:
            kb = db.query(KnowledgeBase).filter(KnowledgeBase.id == resource_id).first()
            if kb and kb.is_public:
                return True
        owner_id = PermissionService.get_resource_owner(db, resource_type, resource_id)
        if owner_id == user_id:
            return True
        return db.query(ResourcePermission).filter(
            ResourcePermission.resource_type == resource_type,
            ResourcePermission.resource_id == resource_id,
            ResourcePermission.grantee_user_id == user_id,
            ResourcePermission.permission.in_(["read", "write", "admin"]),
            ResourcePermission.is_active == True,
        ).first() is not None

    @staticmethod
    def require_owner(db: Session, user_id: int, resource_type: str, resource_id: int) -> None:
        if PermissionService.is_admin(db, user_id):
            return
        owner_id = PermissionService.get_resource_owner(db, resource_type, resource_id)
        if owner_id != user_id:
            raise ForbiddenException("只有资源拥有者或管理员可以管理权限")

    @staticmethod
    def require_read(db: Session, user_id: int, resource_type: str, resource_id: int) -> None:
        if not PermissionService.can_read(db, user_id, resource_type, resource_id):
            raise ForbiddenException("无权访问该资源")

    @staticmethod
    def require_kb_upload(db: Session, user_id: int, kb_id: int) -> None:
        """Allow uploading to owned/admin knowledge bases and public shared knowledge bases."""
        if PermissionService.is_admin(db, user_id):
            return
        kb = db.query(KnowledgeBase).filter(KnowledgeBase.id == kb_id).first()
        if not kb:
            raise NotFoundException("知识库不存在")
        if kb.user_id == user_id or kb.is_public:
            return
        raise ForbiddenException("只有知识库拥有者、管理员或公共知识库成员可以上传文件")

    @staticmethod
    def accessible_resource_ids(db: Session, user_id: int, resource_type: str) -> List[int]:
        if PermissionService.is_admin(db, user_id):
            model = PermissionService._resource_model(resource_type)
            query = db.query(model.id)
            if resource_type == PermissionService.DATA_SOURCE:
                query = query.filter(DataSource.is_active == True)
            return [row.id for row in query.all()]

        public_ids: List[int] = []
        if resource_type == PermissionService.KNOWLEDGE_BASE:
            public_ids = [row.id for row in db.query(KnowledgeBase.id).filter(KnowledgeBase.is_public == True).all()]
        rows = db.query(ResourcePermission.resource_id).filter(
            ResourcePermission.resource_type == resource_type,
            ResourcePermission.grantee_user_id == user_id,
            ResourcePermission.permission.in_(["read", "write", "admin"]),
            ResourcePermission.is_active == True,
        ).all()
        return sorted({*public_ids, *(row.resource_id for row in rows)})

    @staticmethod
    def grant(
        db: Session,
        owner_user_id: int,
        resource_type: str,
        resource_id: int,
        grantee_user_id: int,
        permission: str = "read",
    ) -> ResourcePermission:
        PermissionService.require_owner(db, owner_user_id, resource_type, resource_id)
        owner_id = PermissionService.get_resource_owner(db, resource_type, resource_id)
        if owner_id == grantee_user_id:
            raise BizException("不能给资源拥有者重复授权")
        if permission not in ("read", "write", "admin"):
            raise BizException("不支持的权限类型")
        if not db.query(User).filter(User.id == grantee_user_id, User.is_active == True).first():
            raise NotFoundException("被授权用户不存在")

        record = db.query(ResourcePermission).filter(
            ResourcePermission.resource_type == resource_type,
            ResourcePermission.resource_id == resource_id,
            ResourcePermission.grantee_user_id == grantee_user_id,
        ).first()
        if record:
            record.permission = permission
            record.owner_user_id = owner_id
            record.is_active = True
        else:
            record = ResourcePermission(
                resource_type=resource_type,
                resource_id=resource_id,
                owner_user_id=owner_id,
                grantee_user_id=grantee_user_id,
                permission=permission,
                is_active=True,
            )
            db.add(record)
        db.commit()
        db.refresh(record)
        return record

    @staticmethod
    def revoke(db: Session, owner_user_id: int, permission_id: int) -> None:
        record = db.query(ResourcePermission).filter(ResourcePermission.id == permission_id).first()
        if not record:
            raise NotFoundException("授权记录不存在")
        PermissionService.require_owner(db, owner_user_id, record.resource_type, record.resource_id)
        db.delete(record)
        db.commit()

    @staticmethod
    def list_permissions(db: Session, owner_user_id: int, resource_type: str, resource_id: int) -> List[dict]:
        PermissionService.require_owner(db, owner_user_id, resource_type, resource_id)
        rows = (
            db.query(ResourcePermission, User)
            .join(User, User.id == ResourcePermission.grantee_user_id)
            .filter(
                ResourcePermission.resource_type == resource_type,
                ResourcePermission.resource_id == resource_id,
                ResourcePermission.is_active == True,
            )
            .order_by(ResourcePermission.created_at.desc())
            .all()
        )
        return [
            {
                "id": record.id,
                "resource_type": record.resource_type,
                "resource_id": record.resource_id,
                "grantee_user_id": record.grantee_user_id,
                "username": user.username,
                "email": user.email,
                "permission": record.permission,
                "created_at": record.created_at.isoformat() if record.created_at else None,
            }
            for record, user in rows
        ]
