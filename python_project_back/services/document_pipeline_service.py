"""Local document processing pipeline.

This is intentionally written behind a task boundary. Today it can run through
FastAPI BackgroundTasks; later RabbitMQ workers can call the same task runner.
"""
from datetime import datetime
from typing import Dict, List, Optional

from sqlalchemy.orm import Session

from ai.embedding_factory import EmbeddingFactory
from core.exceptions import BizException
from core.settings import settings
from db_models.db_models import DocumentChunk, File, TaskRecord
from services.config_service import ConfigService
from services.file_service import FileService
from utils.db import SessionLocal
from utils.minio_util import minio_client


class DocumentPipelineService:
    """Parse, chunk, embed, and index one uploaded document."""

    @staticmethod
    def run_task(task_id: int) -> None:
        """Entry point for background execution."""
        db = SessionLocal()
        try:
            DocumentPipelineService.run_task_with_session(db, task_id)
        finally:
            db.close()

    @staticmethod
    def run_task_with_session(db: Session, task_id: int) -> Dict:
        task = db.query(TaskRecord).filter(TaskRecord.id == task_id).first()
        if not task:
            raise BizException("任务不存在")
        if task.task_type != "document_pipeline":
            raise BizException("不支持的任务类型")

        db_file = db.query(File).filter(File.id == task.file_id, File.user_id == task.user_id).first()
        if not db_file:
            DocumentPipelineService._fail(db, task, None, "文件不存在")
            raise BizException("文件不存在")

        try:
            DocumentPipelineService._mark(db, task, db_file, "parsing", "running", 10)
            content_bytes = minio_client.download_file(db_file.file_path)
            text_content = FileService._extract_text(db_file.file_name, content_bytes)
            if not text_content or not text_content.strip():
                raise BizException("文件内容为空或无法解析")

            md_path = DocumentPipelineService._save_markdown(db_file, text_content)
            db_file.md_path = md_path
            db_file.error_msg = None
            db.commit()

            DocumentPipelineService._mark(db, task, db_file, "chunking", "running", 35)
            chunks = DocumentPipelineService._chunk_markdown(text_content)
            if not chunks:
                raise BizException("未生成有效切片")

            child_chunks = [item for item in chunks if item["chunk_type"] == "child"]
            DocumentPipelineService._mark(db, task, db_file, "embedding", "running", 65)
            embeddings = DocumentPipelineService._embed_chunks(
                db,
                task,
                db_file,
                [item["content"] for item in child_chunks],
            )

            DocumentPipelineService._mark(db, task, db_file, "indexing", "running", 88)
            DocumentPipelineService._replace_chunks(db, db_file.id, chunks, embeddings)
            db_file.chunk_count = len(child_chunks)
            db_file.status = "finished"
            db_file.error_msg = None

            task.status = "success"
            task.stage = "finished"
            task.progress = 100
            task.result = {
                "file_id": db_file.id,
                "md_path": md_path,
                "chunk_count": len(child_chunks),
                "parent_count": len(chunks) - len(child_chunks),
            }
            task.finished_at = datetime.now()
            db.commit()
            return task.result
        except Exception as exc:
            DocumentPipelineService._fail(db, task, db_file, str(exc))
            raise

    @staticmethod
    def _mark(
        db: Session,
        task: TaskRecord,
        db_file: Optional[File],
        stage: str,
        status: str,
        progress: int,
    ) -> None:
        task.stage = stage
        task.status = status
        task.progress = progress
        if task.started_at is None:
            task.started_at = datetime.now()
        if db_file:
            db_file.status = stage
            db_file.updated_at = datetime.now()
        db.commit()

    @staticmethod
    def _fail(db: Session, task: TaskRecord, db_file: Optional[File], error_msg: str) -> None:
        task.status = "failed"
        task.error_msg = error_msg
        task.finished_at = datetime.now()
        if db_file:
            db_file.status = "failed"
            db_file.error_msg = error_msg
            db_file.updated_at = datetime.now()
        db.commit()

    @staticmethod
    def _save_markdown(db_file: File, text_content: str) -> str:
        md_path = f"{db_file.file_path}.parsed.md"
        minio_client.upload_file(
            object_name=md_path,
            data=text_content.encode("utf-8"),
            content_type="text/markdown; charset=utf-8",
            length=len(text_content.encode("utf-8")),
        )
        return md_path

    @staticmethod
    def _chunk_markdown(
        text: str,
        parent_size: int = 1800,
        child_size: int = 420,
        child_overlap: int = 80,
    ) -> List[Dict]:
        """Create Small-to-Big parent/child chunks from markdown text."""
        sections = DocumentPipelineService._split_markdown_sections(text)
        chunks: List[Dict] = []
        parent_seq = 0

        for section in sections:
            section_text = section["content"].strip()
            if not section_text:
                continue
            parent_texts = FileService._split_text(section_text, chunk_size=parent_size, chunk_overlap=0)
            for parent_text in parent_texts:
                parent_ref = f"p{parent_seq}"
                chunks.append({
                    "content": parent_text,
                    "chunk_type": "parent",
                    "heading_path": section["heading_path"],
                    "token_count": max(1, len(parent_text) // 2),
                    "parent_ref": None,
                    "local_ref": parent_ref,
                })
                children = FileService._split_text(parent_text, chunk_size=child_size, chunk_overlap=child_overlap)
                for child_text in children:
                    if child_text and child_text.strip():
                        chunks.append({
                            "content": child_text,
                            "chunk_type": "child",
                            "heading_path": section["heading_path"],
                            "token_count": max(1, len(child_text) // 2),
                            "parent_ref": parent_ref,
                            "local_ref": None,
                        })
                parent_seq += 1

        return chunks

    @staticmethod
    def _split_markdown_sections(text: str) -> List[Dict]:
        sections: List[Dict] = []
        heading_stack: List[str] = []
        current_lines: List[str] = []
        current_heading = None

        def flush() -> None:
            if current_lines:
                sections.append({
                    "heading_path": " / ".join(heading_stack) if heading_stack else current_heading,
                    "content": "\n".join(current_lines).strip(),
                })

        for line in text.splitlines():
            stripped = line.strip()
            if stripped.startswith("#"):
                flush()
                current_lines = [line]
                level = len(stripped) - len(stripped.lstrip("#"))
                title = stripped.lstrip("#").strip()
                heading_stack = heading_stack[: max(level - 1, 0)]
                heading_stack.append(title)
                current_heading = " / ".join(heading_stack)
            else:
                current_lines.append(line)

        flush()
        if not sections and text.strip():
            return [{"heading_path": None, "content": text.strip()}]
        return sections

    @staticmethod
    def _nearest_heading(full_text: str, chunk: str) -> Optional[str]:
        start = full_text.find(chunk[: min(30, len(chunk))])
        if start <= 0:
            return None
        prefix = full_text[:start]
        headings = []
        for line in prefix.splitlines():
            stripped = line.strip()
            if stripped.startswith("#"):
                headings.append(stripped.lstrip("#").strip())
        return " / ".join(headings[-3:]) if headings else None

    @staticmethod
    def _embed_chunks(
        db: Session,
        task: TaskRecord,
        db_file: File,
        chunks: List[str],
    ) -> List[List[float]]:
        config = ConfigService.get_llm_config(db, task.user_id, "embedding") or {
            "provider": settings.EMBEDDING_PROVIDER,
            "model_name": settings.EMBEDDING_MODEL,
            "api_key": settings.EMBEDDING_API_KEY,
            "base_url": settings.EMBEDDING_BASE_URL,
        }
        client = EmbeddingFactory.create_client(
            provider=config.get("provider", "openai"),
            api_key=config.get("api_key"),
            base_url=config.get("base_url"),
        )
        def on_embedding_progress(done: int, total: int) -> None:
            if total <= 0:
                return
            progress = 65 + int((done / total) * 21)
            DocumentPipelineService._mark(db, task, db_file, "embedding", "running", min(progress, 86))

        return EmbeddingFactory.embed_texts(
            client,
            config.get("model_name", settings.EMBEDDING_MODEL),
            chunks,
            batch_size=25,
            progress_callback=on_embedding_progress,
        )

    @staticmethod
    def _replace_chunks(
        db: Session,
        file_id: int,
        chunks: List[Dict],
        child_embeddings: List[List[float]],
    ) -> None:
        db.query(DocumentChunk).filter(DocumentChunk.file_id == file_id).delete()
        parent_id_by_ref: Dict[str, int] = {}
        child_embedding_idx = 0

        for idx, item in enumerate(chunks):
            parent_chunk_id = parent_id_by_ref.get(item.get("parent_ref"))
            embedding = None
            if item["chunk_type"] == "child":
                embedding = child_embeddings[child_embedding_idx] if child_embedding_idx < len(child_embeddings) else None
                child_embedding_idx += 1

            chunk = DocumentChunk(
                file_id=file_id,
                parent_chunk_id=parent_chunk_id,
                content=item["content"],
                embedding=embedding,
                chunk_index=idx,
                chunk_type=item["chunk_type"],
                heading_path=item["heading_path"],
                token_count=item["token_count"],
                page_num=None,
            )
            db.add(chunk)
            db.flush()
            if item["chunk_type"] == "parent" and item.get("local_ref"):
                parent_id_by_ref[item["local_ref"]] = chunk.id
        db.commit()
