"""Wiki service.

Wiki is a structured, curated knowledge module. It is intentionally separate
from RAG documents: entries are editable, categorized, and can be cited by the
Agent as high-confidence knowledge.
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import re

from sqlalchemy import or_
from sqlalchemy.orm import Session

from ai.embedding_factory import EmbeddingFactory
from core.exceptions import BizException, NotFoundException
from core.settings import settings
from db_models.db_models import ResourcePermission, WikiCategory, WikiEntry, WikiEntryChunk, WikiEntryVersion
from db_models.schemas import WikiCategoryCreateRequest, WikiEntryCreateRequest, WikiEntryUpdateRequest
from services.audit_service import AuditService
from services.config_service import ConfigService
from services.permission_service import PermissionService


class WikiService:
    """CRUD and search for Wiki categories and entries."""

    STOPWORDS = {
        "公司", "如何", "怎么", "怎样", "什么", "一下", "请问", "请",
        "的", "了", "吗", "呢", "啊", "我", "我们", "你", "你们",
        "员工", "可以", "能否",
    }
    IMPORTANT_TERMS = (
        "放假制度", "年假制度", "请假制度", "休假制度", "考勤制度",
        "放假", "年假", "休假", "请假", "调休", "假期", "制度",
        "规定", "规章", "办法", "政策", "流程", "审批",
    )
    CHUNK_SIZE = 900
    CHUNK_OVERLAP = 120

    @staticmethod
    def category_to_dict(item: WikiCategory) -> Dict[str, Any]:
        return {
            "id": item.id,
            "name": item.name,
            "description": item.description,
            "sort_order": item.sort_order,
            "created_at": item.created_at.isoformat() if item.created_at else None,
            "updated_at": item.updated_at.isoformat() if item.updated_at else None,
        }

    @staticmethod
    def entry_to_dict(item: WikiEntry, include_content: bool = True, is_owner: bool = False) -> Dict[str, Any]:
        data = {
            "id": item.id,
            "category_id": item.category_id,
            "title": item.title,
            "summary": item.summary,
            "tags": item.tags or [],
            "status": item.status,
            "user_id": item.user_id,
            "is_owner": is_owner,
            "created_at": item.created_at.isoformat() if item.created_at else None,
            "updated_at": item.updated_at.isoformat() if item.updated_at else None,
        }
        if include_content:
            data["content"] = item.content
        else:
            data["snippet"] = (item.summary or item.content or "")[:240]
        return data

    @staticmethod
    def version_to_dict(item: WikiEntryVersion) -> Dict[str, Any]:
        return {
            "id": item.id,
            "entry_id": item.entry_id,
            "version_no": item.version_no,
            "title": item.title,
            "summary": item.summary,
            "content": item.content,
            "tags": item.tags or [],
            "status": item.status,
            "change_note": item.change_note,
            "created_at": item.created_at.isoformat() if item.created_at else None,
        }

    @staticmethod
    def _snapshot_entry(db: Session, user_id: int, entry: WikiEntry, change_note: str) -> WikiEntryVersion:
        latest = db.query(WikiEntryVersion.version_no).filter(
            WikiEntryVersion.entry_id == entry.id,
        ).order_by(WikiEntryVersion.version_no.desc()).first()
        version = WikiEntryVersion(
            entry_id=entry.id,
            user_id=user_id,
            version_no=(latest[0] if latest else 0) + 1,
            title=entry.title,
            summary=entry.summary,
            content=entry.content,
            tags=entry.tags,
            status=entry.status,
            change_note=change_note,
        )
        db.add(version)
        return version

    @staticmethod
    def _query_terms(text: str) -> List[str]:
        normalized = re.sub(r"[，。！？；：、,.!?;:\s]+", " ", text or "").strip().lower()
        raw_terms = [term for term in normalized.split(" ") if term]
        compact = re.sub(r"\s+", "", normalized)
        terms = set()
        for term in WikiService.IMPORTANT_TERMS:
            if term in compact:
                terms.add(term)
        for term in raw_terms:
            if len(term) >= 2 and term not in WikiService.STOPWORDS:
                terms.add(term)
        for size in (2, 3, 4):
            for idx in range(max(len(compact) - size + 1, 0)):
                term = compact[idx : idx + size]
                if term not in WikiService.STOPWORDS:
                    terms.add(term)
        domain_aliases = {
            "年假": ["放假", "休假", "假期", "假"],
            "放假": ["年假", "休假", "假期", "假"],
            "休假": ["年假", "放假", "假期", "假"],
            "请假": ["休假", "假期", "审批"],
            "制度": ["规定", "规章", "办法", "政策"],
            "规定": ["制度", "规章", "办法", "政策"],
        }
        for term in list(terms):
            for alias in domain_aliases.get(term, []):
                terms.add(alias)
        def term_weight(term: str) -> tuple[int, int]:
            important = 1 if term in WikiService.IMPORTANT_TERMS else 0
            return important, len(term)

        return sorted(terms, key=term_weight, reverse=True)[:16]

    @staticmethod
    def _search_terms(text: str) -> List[str]:
        terms = WikiService._query_terms(text)
        normalized = re.sub(r"[，。！？；：、,.!?;:\s]+", "", text or "").strip().lower()
        if normalized and normalized not in terms:
            terms.append(normalized)
        return terms

    @staticmethod
    def _wiki_score(item: WikiEntry, terms: List[str]) -> int:
        title = (item.title or "").lower()
        summary = (item.summary or "").lower()
        content = (item.content or "").lower()
        tags = " ".join(item.tags or []).lower()
        score = 0
        for term in terms:
            if term in title:
                score += 12
            if term in tags:
                score += 8
            if term in summary:
                score += 5
            if term in content:
                score += 2
        return score

    @staticmethod
    def _matched_snippet(item: WikiEntry, terms: List[str], fallback_size: int = 180) -> str:
        fields = [
            re.sub(r"\s+", " ", item.content or "").strip(),
            item.summary or "",
            " ".join(item.tags or []),
            item.title or "",
        ]
        for term in terms:
            if not term:
                continue
            for value in fields:
                lower_value = value.lower()
                idx = lower_value.find(term.lower())
                if idx >= 0:
                    start = max(idx - 55, 0)
                    end = min(idx + len(term) + 110, len(value))
                    prefix = "..." if start > 0 else ""
                    suffix = "..." if end < len(value) else ""
                    return f"{prefix}{value[start:end]}{suffix}"
        return (item.summary or re.sub(r"\s+", " ", item.content or "").strip() or "")[:fallback_size]

    @staticmethod
    def _embedding_config(db: Session, user_id: int) -> dict:
        return ConfigService.get_llm_config(db, user_id, "embedding") or {
            "provider": settings.EMBEDDING_PROVIDER,
            "model_name": settings.EMBEDDING_MODEL,
            "api_key": settings.EMBEDDING_API_KEY,
            "base_url": settings.EMBEDDING_BASE_URL,
        }

    @staticmethod
    def _entry_index_text(entry: WikiEntry) -> str:
        tags = "、".join(entry.tags or [])
        parts = [
            f"标题：{entry.title or ''}",
            f"摘要：{entry.summary or ''}",
            f"标签：{tags}",
            f"正文：{entry.content or ''}",
        ]
        return "\n".join(part for part in parts if part.strip())

    @staticmethod
    def _split_text(text: str, chunk_size: int = CHUNK_SIZE, chunk_overlap: int = CHUNK_OVERLAP) -> List[str]:
        text = re.sub(r"\n{3,}", "\n\n", text or "").strip()
        if not text:
            return []
        if len(text) <= chunk_size:
            return [text]
        chunks = []
        start = 0
        step = max(chunk_size - chunk_overlap, 1)
        while start < len(text):
            end = min(start + chunk_size, len(text))
            chunks.append(text[start:end])
            if end >= len(text):
                break
            start += step
        return chunks

    @staticmethod
    def _cosine_similarity(vec1: List[float], vec2: List[float]) -> float:
        a = np.array(vec1 or [], dtype=float)
        b = np.array(vec2 or [], dtype=float)
        if a.size == 0 or b.size == 0 or a.size != b.size:
            return 0.0
        denom = np.linalg.norm(a) * np.linalg.norm(b)
        if denom == 0:
            return 0.0
        return float(np.dot(a, b) / denom)

    @staticmethod
    def rebuild_entry_index(db: Session, user_id: int, entry: WikiEntry) -> bool:
        """Rebuild semantic chunks for one Wiki entry.

        Indexing is best-effort: editing Wiki content must not fail just because
        the local embedding model is temporarily unavailable.
        """
        db.query(WikiEntryChunk).filter(WikiEntryChunk.entry_id == entry.id).delete()
        if entry.is_deleted or entry.status != "published":
            db.commit()
            return False

        chunks = WikiService._split_text(WikiService._entry_index_text(entry))
        if not chunks:
            db.commit()
            return False

        try:
            config = WikiService._embedding_config(db, user_id)
            client = EmbeddingFactory.create_client(
                provider=config.get("provider", settings.EMBEDDING_PROVIDER),
                api_key=config.get("api_key", settings.EMBEDDING_API_KEY),
                base_url=config.get("base_url", settings.EMBEDDING_BASE_URL),
            )
            model_name = config.get("model_name", settings.EMBEDDING_MODEL)
            embeddings = EmbeddingFactory.embed_texts(client, model_name, chunks)
        except Exception:
            db.rollback()
            return False

        for index, chunk_text in enumerate(chunks):
            db.add(
                WikiEntryChunk(
                    entry_id=entry.id,
                    user_id=entry.user_id,
                    content=chunk_text,
                    chunk_index=index,
                    heading_path=entry.title,
                    token_count=len(chunk_text),
                    embedding=embeddings[index] if index < len(embeddings) else None,
                    embedding_provider=config.get("provider", settings.EMBEDDING_PROVIDER),
                    embedding_model=model_name,
                )
            )
        db.commit()
        return True

    @staticmethod
    def _semantic_candidates(
        db: Session,
        user_id: int,
        query_text: str,
        limit: int,
    ) -> List[Tuple[WikiEntry, float, Optional[WikiEntryChunk]]]:
        try:
            config = WikiService._embedding_config(db, user_id)
            client = EmbeddingFactory.create_client(
                provider=config.get("provider", settings.EMBEDDING_PROVIDER),
                api_key=config.get("api_key", settings.EMBEDDING_API_KEY),
                base_url=config.get("base_url", settings.EMBEDDING_BASE_URL),
            )
            model_name = config.get("model_name", settings.EMBEDDING_MODEL)
            query_embedding = EmbeddingFactory.embed_query(client, model_name, query_text)
        except Exception:
            return []

        try:
            visible_ids = [
                row[0]
                for row in WikiService._visible_entry_query(db, user_id)
                .filter(WikiEntry.status == "published")
                .with_entities(WikiEntry.id)
                .all()
            ]
            if not visible_ids:
                return []
            rows = (
                db.query(WikiEntryChunk, WikiEntry)
                .join(WikiEntry, WikiEntryChunk.entry_id == WikiEntry.id)
                .filter(WikiEntryChunk.entry_id.in_(visible_ids))
                .filter(WikiEntryChunk.embedding.isnot(None))
                .limit(200)
                .all()
            )
        except Exception:
            db.rollback()
            return []
        best_by_entry: Dict[int, Tuple[WikiEntry, float, Optional[WikiEntryChunk]]] = {}
        for chunk, entry in rows:
            score = WikiService._cosine_similarity(query_embedding, chunk.embedding)
            current = best_by_entry.get(entry.id)
            if current is None or score > current[1]:
                best_by_entry[entry.id] = (entry, score, chunk)
        return sorted(best_by_entry.values(), key=lambda item: item[1], reverse=True)[:limit]

    @staticmethod
    def list_categories(db: Session, user_id: int) -> List[Dict[str, Any]]:
        query = db.query(WikiCategory).filter(WikiCategory.is_deleted == False)
        if not PermissionService.is_admin(db, user_id):
            query = query.filter(WikiCategory.user_id == user_id)
        rows = query.order_by(WikiCategory.sort_order.asc(), WikiCategory.created_at.desc()).all()
        return [WikiService.category_to_dict(item) for item in rows]

    @staticmethod
    def create_category(db: Session, user_id: int, req: WikiCategoryCreateRequest) -> WikiCategory:
        item = WikiCategory(
            user_id=user_id,
            name=req.name,
            description=req.description,
            sort_order=req.sort_order,
            is_deleted=False,
        )
        db.add(item)
        db.commit()
        db.refresh(item)
        AuditService.record(
            db,
            user_id=user_id,
            resource_type="wiki_category",
            resource_id=item.id,
            action="wiki.category.create",
            metadata={"name": item.name},
        )
        return item

    @staticmethod
    def _visible_entry_query(db: Session, user_id: int):
        query = db.query(WikiEntry).filter(WikiEntry.is_deleted == False)
        if PermissionService.is_admin(db, user_id):
            return query
        granted_ids = db.query(ResourcePermission.resource_id).filter(
            ResourcePermission.resource_type == PermissionService.WIKI_ENTRY,
            ResourcePermission.grantee_user_id == user_id,
            ResourcePermission.permission.in_(["read", "write", "admin"]),
            ResourcePermission.is_active == True,
        )
        return query.filter(
            or_(
                WikiEntry.user_id == user_id,
                WikiEntry.id.in_(granted_ids),
            )
        )

    @staticmethod
    def list_entries(
        db: Session,
        user_id: int,
        keyword: Optional[str] = None,
        category_id: Optional[int] = None,
        status: Optional[str] = None,
        page: int = 1,
        page_size: int = 20,
    ) -> Dict[str, Any]:
        query = WikiService._visible_entry_query(db, user_id)
        if category_id:
            query = query.filter(WikiEntry.category_id == category_id)
        if status:
            query = query.filter(WikiEntry.status == status)
        elif not PermissionService.is_admin(db, user_id):
            query = query.filter(or_(WikiEntry.user_id == user_id, WikiEntry.status == "published"))
        if keyword:
            conditions = []
            for term in WikiService._search_terms(keyword):
                pattern = f"%{term}%"
                conditions.extend([
                    WikiEntry.title.ilike(pattern),
                    WikiEntry.summary.ilike(pattern),
                    WikiEntry.content.ilike(pattern),
                ])
            if conditions:
                query = query.filter(or_(*conditions))
        total = query.count()
        if keyword:
            terms = WikiService._search_terms(keyword)
            all_rows = query.order_by(WikiEntry.updated_at.desc(), WikiEntry.created_at.desc()).limit(200).all()
            rows = sorted(
                all_rows,
                key=lambda item: (WikiService._wiki_score(item, terms), item.updated_at or item.created_at),
                reverse=True,
            )[(page - 1) * page_size : page * page_size]
        else:
            rows = (
                query.order_by(WikiEntry.updated_at.desc(), WikiEntry.created_at.desc())
                .offset((page - 1) * page_size)
                .limit(page_size)
                .all()
            )
        return {
            "total": total,
            "page": page,
            "page_size": page_size,
            "items": [
                {
                    **WikiService.entry_to_dict(item, include_content=False, is_owner=item.user_id == user_id),
                    "matched_snippet": WikiService._matched_snippet(item, WikiService._search_terms(keyword)) if keyword else None,
                }
                for item in rows
            ],
        }

    @staticmethod
    def get_entry(db: Session, user_id: int, entry_id: int) -> WikiEntry:
        entry = db.query(WikiEntry).filter(WikiEntry.id == entry_id, WikiEntry.is_deleted == False).first()
        if not entry:
            raise NotFoundException("Wiki 条目不存在")
        if entry.user_id != user_id and entry.status != "published":
            PermissionService.require_read(db, user_id, PermissionService.WIKI_ENTRY, entry_id)
        elif entry.user_id != user_id:
            PermissionService.require_read(db, user_id, PermissionService.WIKI_ENTRY, entry_id)
        return entry

    @staticmethod
    def create_entry(db: Session, user_id: int, req: WikiEntryCreateRequest) -> WikiEntry:
        if req.category_id:
            category = db.query(WikiCategory).filter(
                WikiCategory.id == req.category_id,
                WikiCategory.is_deleted == False,
            ).first()
            if not category:
                raise BizException("Wiki 分类不存在")
            if category.user_id != user_id and not PermissionService.is_admin(db, user_id):
                raise BizException("不能使用其他用户的 Wiki 分类")
        entry = WikiEntry(
            user_id=user_id,
            category_id=req.category_id,
            title=req.title,
            summary=req.summary,
            content=req.content,
            tags=req.tags,
            status=req.status,
            is_deleted=False,
        )
        db.add(entry)
        db.commit()
        db.refresh(entry)
        AuditService.record(
            db,
            user_id=user_id,
            resource_type="wiki_entry",
            resource_id=entry.id,
            action="wiki.entry.create",
            metadata={"title": entry.title, "status": entry.status},
        )
        WikiService.rebuild_entry_index(db, user_id, entry)
        return entry

    @staticmethod
    def update_entry(db: Session, user_id: int, entry_id: int, req: WikiEntryUpdateRequest) -> WikiEntry:
        PermissionService.require_owner(db, user_id, PermissionService.WIKI_ENTRY, entry_id)
        entry = db.query(WikiEntry).filter(WikiEntry.id == entry_id, WikiEntry.is_deleted == False).first()
        if not entry:
            raise NotFoundException("Wiki 条目不存在")

        WikiService._snapshot_entry(db, user_id, entry, "更新前快照")
        data = req.model_dump(exclude_unset=True)
        data.pop("change_note", None)
        for key, value in data.items():
            setattr(entry, key, value)
        db.commit()
        db.refresh(entry)
        AuditService.record(
            db,
            user_id=user_id,
            resource_type="wiki_entry",
            resource_id=entry.id,
            action="wiki.entry.update",
            metadata={"title": entry.title, "status": entry.status},
        )
        WikiService.rebuild_entry_index(db, user_id, entry)
        return entry

    @staticmethod
    def list_versions(db: Session, user_id: int, entry_id: int) -> List[Dict[str, Any]]:
        WikiService.get_entry(db, user_id, entry_id)
        rows = db.query(WikiEntryVersion).filter(
            WikiEntryVersion.entry_id == entry_id,
        ).order_by(WikiEntryVersion.version_no.desc()).all()
        return [WikiService.version_to_dict(item) for item in rows]

    @staticmethod
    def restore_version(db: Session, user_id: int, entry_id: int, version_id: int) -> WikiEntry:
        PermissionService.require_owner(db, user_id, PermissionService.WIKI_ENTRY, entry_id)
        entry = db.query(WikiEntry).filter(WikiEntry.id == entry_id, WikiEntry.is_deleted == False).first()
        if not entry:
            raise NotFoundException("Wiki 条目不存在")
        version = db.query(WikiEntryVersion).filter(
            WikiEntryVersion.id == version_id,
            WikiEntryVersion.entry_id == entry_id,
        ).first()
        if not version:
            raise NotFoundException("Wiki 历史版本不存在")

        WikiService._snapshot_entry(db, user_id, entry, f"恢复到版本 {version.version_no} 前快照")
        entry.title = version.title
        entry.summary = version.summary
        entry.content = version.content
        entry.tags = version.tags
        entry.status = version.status
        db.commit()
        db.refresh(entry)
        AuditService.record(
            db,
            user_id=user_id,
            resource_type="wiki_entry",
            resource_id=entry.id,
            action="wiki.entry.restore",
            metadata={"version_no": version.version_no},
        )
        WikiService.rebuild_entry_index(db, user_id, entry)
        return entry

    @staticmethod
    def delete_entry(db: Session, user_id: int, entry_id: int) -> None:
        PermissionService.require_owner(db, user_id, PermissionService.WIKI_ENTRY, entry_id)
        entry = db.query(WikiEntry).filter(WikiEntry.id == entry_id, WikiEntry.is_deleted == False).first()
        if not entry:
            raise NotFoundException("Wiki 条目不存在")
        entry.is_deleted = True
        db.query(WikiEntryChunk).filter(WikiEntryChunk.entry_id == entry.id).delete()
        db.commit()
        AuditService.record(
            db,
            user_id=user_id,
            resource_type="wiki_entry",
            resource_id=entry.id,
            action="wiki.entry.delete",
            metadata={"title": entry.title},
        )

    @staticmethod
    def search_for_agent(db: Session, user_id: int, query_text: str, limit: int = 5) -> List[Dict[str, Any]]:
        terms = WikiService._query_terms(query_text)
        result_by_id: Dict[int, Dict[str, Any]] = {}
        try:
            semantic_matches = WikiService._semantic_candidates(db, user_id, query_text, limit=max(limit * 2, 8))
        except Exception:
            db.rollback()
            semantic_matches = []
        for entry, score, chunk in semantic_matches:
            if score < 0.15:
                continue
            item = WikiService.entry_to_dict(entry, include_content=False, is_owner=entry.user_id == user_id)
            item["retrieval_score"] = round(score, 4)
            item["retrieval_source"] = "semantic"
            if chunk:
                item["matched_chunk"] = chunk.content[:360]
            result_by_id[entry.id] = item

        query = WikiService._visible_entry_query(db, user_id).filter(WikiEntry.status == "published")
        if terms:
            conditions = []
            for term in terms:
                pattern = f"%{term}%"
                conditions.extend([
                    WikiEntry.title.ilike(pattern),
                    WikiEntry.summary.ilike(pattern),
                    WikiEntry.content.ilike(pattern),
                ])
            query = query.filter(or_(*conditions))

        candidates = query.order_by(WikiEntry.updated_at.desc(), WikiEntry.created_at.desc()).limit(50).all()
        ranked = sorted(
            candidates,
            key=lambda item: (WikiService._wiki_score(item, terms), item.updated_at or item.created_at),
            reverse=True,
        )
        for item in ranked:
            text_score = WikiService._wiki_score(item, terms)
            if terms and text_score <= 0:
                continue
            existing = result_by_id.get(item.id)
            if existing:
                existing["retrieval_score"] = round(float(existing.get("retrieval_score") or 0) + text_score / 100, 4)
                existing["retrieval_source"] = "hybrid"
                continue
            data = WikiService.entry_to_dict(item, include_content=False, is_owner=item.user_id == user_id)
            data["retrieval_score"] = round(text_score / 100, 4)
            data["retrieval_source"] = "keyword"
            result_by_id[item.id] = data

        return sorted(
            result_by_id.values(),
            key=lambda item: (float(item.get("retrieval_score") or 0), item.get("updated_at") or item.get("created_at") or ""),
            reverse=True,
        )[:limit]


