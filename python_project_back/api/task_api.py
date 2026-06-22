"""Task center API."""
from typing import Optional

from fastapi import APIRouter, BackgroundTasks, Depends
from sqlalchemy.orm import Session

from core.middleware import get_current_user
from core.response import success
from services.document_pipeline_service import DocumentPipelineService
from services.task_service import TaskService
from utils.db import get_db

router = APIRouter(prefix="/tasks", tags=["任务中心"])


@router.get("", summary="任务列表")
def list_tasks(
    page: int = 1,
    page_size: int = 20,
    status: Optional[str] = None,
    file_id: Optional[int] = None,
    db: Session = Depends(get_db),
    current_user_id: int = Depends(get_current_user),
):
    result = TaskService.list_tasks(
        db,
        user_id=current_user_id,
        page=page,
        page_size=page_size,
        status=status,
        file_id=file_id,
    )
    return success(data=result, msg="获取成功")


@router.get("/{task_id}", summary="任务详情")
def get_task(
    task_id: int,
    db: Session = Depends(get_db),
    current_user_id: int = Depends(get_current_user),
):
    task = TaskService.get_task(db, current_user_id, task_id)
    return success(data=TaskService.to_dict(task), msg="获取成功")


@router.post("/{task_id}/retry", summary="重试任务")
def retry_task(
    task_id: int,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    current_user_id: int = Depends(get_current_user),
):
    task = TaskService.reset_for_retry(db, current_user_id, task_id)
    background_tasks.add_task(DocumentPipelineService.run_task, task.id)
    return success(data=TaskService.to_dict(task), msg="任务已重新提交")
