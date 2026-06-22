"""Task records for long-running pipeline work."""
from typing import Any, Dict, Optional

from sqlalchemy.orm import Session

from core.exceptions import BizException, NotFoundException
from db_models.db_models import File, TaskRecord


class TaskService:
    """Query and mutate task_records."""

    @staticmethod
    def to_dict(task: TaskRecord) -> Dict[str, Any]:
        return {
            "id": task.id,
            "task_type": task.task_type,
            "resource_type": task.resource_type,
            "resource_id": task.resource_id,
            "file_id": task.file_id,
            "kb_id": task.kb_id,
            "stage": task.stage,
            "status": task.status,
            "progress": task.progress,
            "payload": task.payload,
            "result": task.result,
            "error_msg": task.error_msg,
            "retry_count": task.retry_count,
            "max_retries": task.max_retries,
            "started_at": task.started_at.isoformat() if task.started_at else None,
            "finished_at": task.finished_at.isoformat() if task.finished_at else None,
            "created_at": task.created_at.isoformat() if task.created_at else None,
            "updated_at": task.updated_at.isoformat() if task.updated_at else None,
        }

    @staticmethod
    def create_document_pipeline_task(
        db: Session,
        user_id: int,
        file_id: int,
        kb_id: Optional[int] = None,
    ) -> TaskRecord:
        db_file = db.query(File).filter(File.id == file_id, File.user_id == user_id).first()
        if not db_file:
            raise NotFoundException("文件不存在")

        task = TaskRecord(
            user_id=user_id,
            task_type="document_pipeline",
            resource_type="file",
            resource_id=file_id,
            file_id=file_id,
            kb_id=kb_id if kb_id is not None else db_file.kb_id,
            stage="pending",
            status="pending",
            progress=0,
            payload={"file_name": db_file.file_name, "file_path": db_file.file_path},
        )
        db.add(task)
        db.commit()
        db.refresh(task)
        return task

    @staticmethod
    def list_tasks(
        db: Session,
        user_id: int,
        page: int = 1,
        page_size: int = 20,
        status: Optional[str] = None,
        file_id: Optional[int] = None,
    ) -> Dict[str, Any]:
        query = db.query(TaskRecord).filter(TaskRecord.user_id == user_id)
        if status:
            query = query.filter(TaskRecord.status == status)
        if file_id:
            query = query.filter(TaskRecord.file_id == file_id)

        total = query.count()
        tasks = (
            query.order_by(TaskRecord.created_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
            .all()
        )
        return {
            "total": total,
            "page": page,
            "page_size": page_size,
            "items": [TaskService.to_dict(task) for task in tasks],
        }

    @staticmethod
    def get_task(db: Session, user_id: int, task_id: int) -> TaskRecord:
        task = db.query(TaskRecord).filter(
            TaskRecord.id == task_id,
            TaskRecord.user_id == user_id,
        ).first()
        if not task:
            raise NotFoundException("任务不存在")
        return task

    @staticmethod
    def reset_for_retry(db: Session, user_id: int, task_id: int) -> TaskRecord:
        task = TaskService.get_task(db, user_id, task_id)
        if task.status not in ("failed", "pending"):
            raise BizException("只有失败或待处理任务可以重试")
        if task.retry_count >= task.max_retries:
            raise BizException("任务已达到最大重试次数")

        task.retry_count += 1
        task.status = "pending"
        task.stage = "pending"
        task.progress = 0
        task.error_msg = None
        task.result = None
        db.commit()
        db.refresh(task)
        return task
