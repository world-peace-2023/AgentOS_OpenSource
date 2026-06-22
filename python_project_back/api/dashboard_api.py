"""
仪表盘数据统计 API
提供首页真实的统计数据和最近动态
"""
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from sqlalchemy import func, or_

from utils.db import get_db
from core.middleware import get_current_user
from core.response import success
from db_models.db_models import AuditLog, DataSource, Feedback, KnowledgeBase, File, Conversation, Message, TaskRecord
from services.permission_service import PermissionService

router = APIRouter(prefix="/dashboard", tags=["仪表盘"])


@router.get("/stats", summary="首页统计数据")
def get_dashboard_stats(
    db: Session = Depends(get_db),
    current_user_id: int = Depends(get_current_user),
):
    PermissionService.require_menu(db, current_user_id, "home")
    """
    获取当前用户的首页统计数据
    - 知识库数量
    - 文件数量
    - 对话次数（消息数）
    - 当前用户账号状态
    """
    accessible_kb_ids = PermissionService.accessible_resource_ids(
        db, current_user_id, PermissionService.KNOWLEDGE_BASE,
    )
    accessible_data_source_ids = PermissionService.accessible_resource_ids(
        db, current_user_id, PermissionService.DATA_SOURCE,
    )
    kb_count = (
        db.query(KnowledgeBase)
        .filter(or_(KnowledgeBase.user_id == current_user_id, KnowledgeBase.id.in_(accessible_kb_ids)))
        .count()
    )
    data_source_count = (
        db.query(DataSource)
        .filter(
            DataSource.is_active == True,
            or_(DataSource.user_id == current_user_id, DataSource.id.in_(accessible_data_source_ids)),
        )
        .count()
    )
    file_count = db.query(File).filter(File.user_id == current_user_id).count()
    message_count = (
        db.query(Message)
        .join(Conversation)
        .filter(Conversation.user_id == current_user_id, Message.role == "user")
        .count()
    )
    task_query = db.query(TaskRecord).filter(TaskRecord.user_id == current_user_id)
    pending_task_count = task_query.filter(TaskRecord.status == "pending").count()
    running_task_count = task_query.filter(TaskRecord.status == "running").count()
    processing_task_count = pending_task_count + running_task_count
    success_task_count = task_query.filter(TaskRecord.status.in_(["success", "completed", "finished"])).count()
    failed_task_count = task_query.filter(TaskRecord.status == "failed").count()
    total_task_count = task_query.count()
    feedback_count = db.query(Feedback).filter(Feedback.user_id == current_user_id).count()
    audit_count = db.query(AuditLog).filter(AuditLog.user_id == current_user_id).count()

    return success(
        data={
            "kb_count": kb_count,
            "data_source_count": data_source_count,
            "file_count": file_count,
            "message_count": message_count,
            # running_task_count is kept for older frontend builds; the new UI uses processing_task_count.
            "running_task_count": processing_task_count,
            "pending_task_count": pending_task_count,
            "processing_task_count": processing_task_count,
            "success_task_count": success_task_count,
            "failed_task_count": failed_task_count,
            "total_task_count": total_task_count,
            "feedback_count": feedback_count,
            "audit_count": audit_count,
            "user_active": True,
        },
        msg="获取成功",
    )


@router.get("/activities", summary="最近动态")
def get_recent_activities(
    db: Session = Depends(get_db),
    current_user_id: int = Depends(get_current_user),
):
    PermissionService.require_menu(db, current_user_id, "home")
    """
    获取当前用户的最近动态时间线
    按时间倒序返回最近的操作记录
    """
    activities = []

    # 最近上传的文件
    recent_files = (
        db.query(File)
        .filter(File.user_id == current_user_id)
        .order_by(File.created_at.desc())
        .limit(3)
        .all()
    )
    for f in recent_files:
        activities.append({
            "type": "file",
            "title": f"上传文件 \"{f.file_name}\"",
            "time": f.created_at.isoformat() if f.created_at else None,
            "timestamp": f.created_at.isoformat() if f.created_at else "",
        })

    # 最近创建的知识库
    recent_kbs = (
        db.query(KnowledgeBase)
        .filter(KnowledgeBase.user_id == current_user_id)
        .order_by(KnowledgeBase.created_at.desc())
        .limit(2)
        .all()
    )
    for kb in recent_kbs:
        activities.append({
            "type": "kb",
            "title": f"创建知识库 \"{kb.name}\"",
            "time": kb.created_at.isoformat() if kb.created_at else None,
            "timestamp": kb.created_at.isoformat() if kb.created_at else "",
        })

    # 最近的对话
    recent_convs = (
        db.query(Conversation)
        .filter(Conversation.user_id == current_user_id)
        .order_by(Conversation.created_at.desc())
        .limit(2)
        .all()
    )
    for conv in recent_convs:
        activities.append({
            "type": "chat",
            "title": f"开始新对话 \"{conv.title or f'对话 {conv.id}'}\"",
            "time": conv.created_at.isoformat() if conv.created_at else None,
            "timestamp": conv.created_at.isoformat() if conv.created_at else "",
        })

    # 按时间倒序排序
    activities.sort(key=lambda x: x["timestamp"], reverse=True)

    return success(data={"activities": activities[:6]}, msg="获取成功")
