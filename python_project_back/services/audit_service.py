"""Audit logging for sensitive or important operations."""
from typing import Any, Dict, Optional

from sqlalchemy.orm import Session

from db_models.db_models import AuditLog


class AuditService:
    """Write best-effort audit logs without breaking user flows."""

    @staticmethod
    def record(
        db: Session,
        user_id: Optional[int],
        resource_type: str,
        action: str,
        resource_id: Optional[Any] = None,
        metadata: Optional[Dict[str, Any]] = None,
        request_id: Optional[str] = None,
        ip: Optional[str] = None,
        user_agent: Optional[str] = None,
    ) -> None:
        try:
            db.add(
                AuditLog(
                    user_id=user_id,
                    resource_type=resource_type,
                    resource_id=str(resource_id) if resource_id is not None else None,
                    action=action,
                    request_id=request_id,
                    ip=ip,
                    user_agent=user_agent,
                    audit_metadata=metadata or {},
                )
            )
            db.commit()
        except Exception as exc:
            db.rollback()
            print(f"[Audit disabled] {exc}", flush=True)
