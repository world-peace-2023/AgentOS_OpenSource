"""
文件管理 API
包含：文件上传、文件列表、文件下载、文件删除、解析触发等
"""
import io
from fastapi import APIRouter, BackgroundTasks, Depends, UploadFile, File as FastAPIFile
from sqlalchemy.orm import Session
from typing import List, Optional

from utils.db import get_db
from core.middleware import get_current_user
from core.response import success, fail
from db_models.schemas import BaseResponse
from services.file_service import FileService
from services.document_pipeline_service import DocumentPipelineService
from services.task_service import TaskService
from fastapi import Form
from ai.llm_factory import LLMFactory
from ai.embedding_factory import EmbeddingFactory
from db_models.db_models import File
from utils.minio_util import minio_client
from core.exceptions import NotFoundException
from services.permission_service import PermissionService

router = APIRouter(prefix="/file", tags=["文件管理"])


@router.post("/upload", summary="上传文件")
async def upload_file(
    background_tasks: BackgroundTasks,
    files: List[UploadFile] = FastAPIFile(..., description="最多10个文件，单个最大50MB"),
    kb_id: Optional[int] = Form(None),
    auto_parse: bool = Form(False),
    db: Session = Depends(get_db),
    current_user_id: int = Depends(get_current_user),
):
    """
    批量上传文件到 MinIO
    - 单次最多10个文件
    - 单个文件最大50MB
    - 支持 pdf / txt / docx / md / csv / json
    - 可选关联到知识库
    """
    PermissionService.require_menu(db, current_user_id, "file")
    files_data = []
    for file in files:
        content = await file.read()
        files_data.append((file.filename, content))

    task = FileService.upload_files(db, current_user_id, files_data, kb_id)
    pipeline_tasks = [TaskService.to_dict(item) for item in getattr(task, "pipeline_tasks", [])]
    if auto_parse:
        for item in getattr(task, "pipeline_tasks", []):
            background_tasks.add_task(DocumentPipelineService.run_task, item.id)

    return success(
        data={
            "task_id": task.id,
            "total_files": task.total_files,
            "processed_files": task.processed_files,
            "failed_files": task.failed_files,
            "status": task.status,
            "pipeline_tasks": pipeline_tasks,
        },
        msg="文件上传完成，解析任务已创建",
    )


@router.get("/list", summary="文件列表")
def list_files(
    kb_id: Optional[int] = None,
    page: int = 1,
    page_size: int = 10,
    db: Session = Depends(get_db),
    current_user_id: int = Depends(get_current_user),
):
    """
    获取当前用户的文件列表
    - 可按知识库筛选
    - 支持分页
    """
    PermissionService.require_menu(db, current_user_id, "file")
    result = FileService.list_files(db, current_user_id, kb_id, page, page_size)
    return success(data=result, msg="获取成功")


@router.get("/{file_id}/download", summary="下载文件")
def download_file(
    file_id: int,
    db: Session = Depends(get_db),
    current_user_id: int = Depends(get_current_user),
):
    """
    获取文件的 MinIO 预签名下载链接
    - 链接有效期1小时
    """
    PermissionService.require_menu(db, current_user_id, "file")
    db_file = db.query(File).filter(File.id == file_id).first()
    if not db_file:
        raise NotFoundException("文件不存在")
    PermissionService.require_read(
        db,
        current_user_id,
        PermissionService.KNOWLEDGE_BASE,
        db_file.kb_id,
    )

    download_url = minio_client.get_presigned_url(db_file.file_path)
    return success(data={"download_url": download_url}, msg="获取下载链接成功")


@router.delete("/{file_id}", summary="删除文件")
def delete_file(
    file_id: int,
    db: Session = Depends(get_db),
    current_user_id: int = Depends(get_current_user),
):
    """
    删除指定文件
    - 同时删除 MinIO 中的文件和数据库记录
    - 同步删除向量切片
    """
    PermissionService.require_menu(db, current_user_id, "file")
    FileService.delete_file(db, file_id, current_user_id)
    return success(msg="删除成功")


@router.post("/{file_id}/parse", summary="触发文件解析")
def parse_file(
    file_id: int,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    current_user_id: int = Depends(get_current_user),
):
    """
    手动触发文件解析和向量化
    - 下载 MinIO 文件
    - 提取文本 -> 分块 -> 向量化 -> 存入 pgvector
    """
    PermissionService.require_menu(db, current_user_id, "file")
    task = TaskService.create_document_pipeline_task(
        db,
        user_id=current_user_id,
        file_id=file_id,
    )
    background_tasks.add_task(DocumentPipelineService.run_task, task.id)
    return success(data={"task": TaskService.to_dict(task)}, msg="解析任务已提交")
