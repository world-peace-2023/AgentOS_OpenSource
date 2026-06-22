"""
文件服务
处理文件上传、MinIO存储、文档解析、向量化存储到pgvector
"""
import io
import os
from typing import List, Optional
from sqlalchemy.orm import Session

from core.exceptions import BizException
from db_models.db_models import File, DocumentChunk, UploadTask, KnowledgeBase
from services.permission_service import PermissionService
from utils.minio_util import minio_client


class FileService:
    """文件服务类"""

    ALLOWED_TYPES = {
        ".pdf": "application/pdf",
        ".txt": "text/plain",
        ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        ".md": "text/markdown",
        ".doc": "application/msword",
        ".csv": "text/csv",
        ".json": "application/json",
    }

    MAX_FILE_SIZE = 50 * 1024 * 1024  # 50MB
    MAX_FILES_PER_UPLOAD = 10

    @staticmethod
    def validate_files(files_data: List[tuple]) -> None:
        """校验上传文件"""
        if len(files_data) > FileService.MAX_FILES_PER_UPLOAD:
            raise BizException(f"单次最多上传 {FileService.MAX_FILES_PER_UPLOAD} 个文件")

        for filename, content in files_data:
            ext = os.path.splitext(filename)[1].lower()
            if ext not in FileService.ALLOWED_TYPES:
                raise BizException(f"不支持的文件类型: {ext}")

            if len(content) > FileService.MAX_FILE_SIZE:
                max_mb = FileService.MAX_FILE_SIZE / (1024 * 1024)
                raise BizException(f"文件 {filename} 超过大小限制（最大 {max_mb}MB）")

    @staticmethod
    def upload_file(
        db: Session,
        user_id: int,
        filename: str,
        content: bytes,
        kb_id: Optional[int] = None,
    ) -> File:
        """上传单个文件到 MinIO 并记录到数据库"""
        if kb_id is not None:
            PermissionService.require_kb_upload(db, user_id, kb_id)
        ext = os.path.splitext(filename)[1].lower()
        mime_type = FileService.ALLOWED_TYPES.get(ext, "application/octet-stream")
        object_name = minio_client.generate_object_name(user_id, filename)

        minio_client.upload_file(
            object_name=object_name,
            data=content,
            content_type=mime_type,
            length=len(content),
        )

        db_file = File(
            kb_id=kb_id,
            file_name=filename,
            file_path=object_name,
            file_type=ext.lstrip("."),
            file_size=len(content),
            user_id=user_id,
            status="uploaded",
        )
        db.add(db_file)
        db.commit()
        db.refresh(db_file)
        return db_file

    @staticmethod
    def upload_files(
        db: Session,
        user_id: int,
        files_data: List[tuple],
        kb_id: Optional[int] = None,
    ) -> UploadTask:
        """批量上传文件"""
        if kb_id is not None:
            PermissionService.require_kb_upload(db, user_id, kb_id)
        FileService.validate_files(files_data)

        task = UploadTask(
            user_id=user_id,
            kb_id=kb_id,
            total_files=len(files_data),
            status="processing",
        )
        db.add(task)
        db.commit()
        db.refresh(task)

        processed = 0
        failed = 0
        errors = []
        pipeline_tasks = []

        for filename, content in files_data:
            try:
                db_file = FileService.upload_file(db, user_id, filename, content, kb_id)
                from services.task_service import TaskService

                pipeline_task = TaskService.create_document_pipeline_task(
                    db,
                    user_id=user_id,
                    file_id=db_file.id,
                    kb_id=kb_id,
                )
                pipeline_tasks.append(pipeline_task)
                processed += 1
            except Exception as e:
                failed += 1
                errors.append(f"{filename}: {str(e)}")

        task.processed_files = processed
        task.failed_files = failed
        task.status = "completed" if failed == 0 else "failed" if processed == 0 else "completed"
        task.error_summary = "\n".join(errors) if errors else None
        db.commit()
        task.pipeline_tasks = pipeline_tasks
        return task

    @staticmethod
    def parse_and_embed_file(
        db: Session,
        file_id: int,
        embedding_client,
        embedding_model: str,
        chunk_size: int = 500,
        chunk_overlap: int = 100,
    ) -> None:
        """解析文件内容，分块，向量化，存入 pgvector（兼容旧调用）"""
        db_file = db.query(File).filter(File.id == file_id).first()
        if not db_file:
            raise BizException("文件不存在")

        from services.task_service import TaskService
        from services.document_pipeline_service import DocumentPipelineService

        task = TaskService.create_document_pipeline_task(
            db,
            user_id=db_file.user_id,
            file_id=db_file.id,
            kb_id=db_file.kb_id,
        )
        DocumentPipelineService.run_task_with_session(db, task.id)

    @staticmethod
    def _extract_text(filename: str, content: bytes) -> str:
        """从文件中提取纯文本内容"""
        ext = os.path.splitext(filename)[1].lower()

        if ext in (".txt", ".md", ".csv", ".json"):
            return content.decode("utf-8", errors="ignore")

        elif ext == ".pdf":
            try:
                import PyPDF2
                reader = PyPDF2.PdfReader(io.BytesIO(content))
                text = ""
                for page in reader.pages:
                    text += page.extract_text() or ""
                return text
            except ImportError:
                raise BizException("PDF解析需要 PyPDF2: pip install PyPDF2")

        elif ext == ".docx":
            try:
                import docx
                doc = docx.Document(io.BytesIO(content))
                return "\n".join([para.text for para in doc.paragraphs])
            except ImportError:
                raise BizException("DOCX解析需要 python-docx: pip install python-docx")

        else:
            raise BizException(f"暂不支持解析 {ext} 文件")

    @staticmethod
    def _split_text(text: str, chunk_size: int = 500, chunk_overlap: int = 50) -> List[str]:
        """按字符长度分块，支持重叠"""
        chunks = []
        start = 0
        text_len = len(text)
        while start < text_len:
            end = min(start + chunk_size, text_len)
            chunks.append(text[start:end])
            start += chunk_size - chunk_overlap
            if start >= end:
                break
        return chunks

    @staticmethod
    def delete_file(db: Session, file_id: int, user_id: int) -> None:
        """删除文件（MinIO + 数据库 + 向量切片）"""
        db_file = db.query(File).filter(File.id == file_id).first()
        if not db_file:
            raise BizException("文件不存在或无权限")

        if db_file.user_id != user_id:
            PermissionService.require_owner(db, user_id, PermissionService.KNOWLEDGE_BASE, db_file.kb_id)

        minio_client.delete_file(db_file.file_path)
        db.delete(db_file)
        db.commit()

    @staticmethod
    def list_files(
        db: Session,
        user_id: int,
        kb_id: Optional[int] = None,
        page: int = 1,
        page_size: int = 10,
    ) -> dict:
        """获取文件列表（分页）"""
        query = db.query(File, KnowledgeBase.name.label("kb_name"), KnowledgeBase.is_public.label("kb_is_public")). \
            outerjoin(KnowledgeBase, File.kb_id == KnowledgeBase.id). \
            filter(File.user_id == user_id)
        if kb_id:
            PermissionService.require_read(db, user_id, PermissionService.KNOWLEDGE_BASE, kb_id)
            query = query.filter(File.kb_id == kb_id)
        else:
            granted_kb_ids = PermissionService.accessible_resource_ids(
                db, user_id, PermissionService.KNOWLEDGE_BASE,
            )
            query = db.query(File, KnowledgeBase.name.label("kb_name"), KnowledgeBase.is_public.label("kb_is_public")). \
                outerjoin(KnowledgeBase, File.kb_id == KnowledgeBase.id). \
                filter(
                    (File.user_id == user_id)
                    | (File.kb_id.in_(granted_kb_ids))
                    | (KnowledgeBase.is_public == True)
                )

        total = query.count()
        rows = query.order_by(File.created_at.desc()).offset((page - 1) * page_size).limit(page_size).all()

        return {
            "total": total,
            "page": page,
            "page_size": page_size,
            "items": [
                {
                    "id": f.File.id,
                    "filename": f.File.file_name,
                    "file_type": f.File.file_type,
                    "size": f.File.file_size,
                    "status": f.File.status,
                    "error_msg": f.File.error_msg,
                    "md_path": f.File.md_path,
                    "chunk_count": f.File.chunk_count,
                    "kb_id": f.File.kb_id,
                    "kb_name": f.kb_name,
                    "kb_is_public": bool(f.kb_is_public),
                    "created_at": f.File.created_at.isoformat() if f.File.created_at else None,
                }
                for f in rows
            ],
        }
