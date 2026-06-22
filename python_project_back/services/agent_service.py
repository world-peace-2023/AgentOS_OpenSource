"""
Unified Agent service.

The Agent owns conversation orchestration and execution traces, while the
existing RAG/Text2SQL services remain reusable capability adapters.
"""
import json
import re
from datetime import datetime
from time import perf_counter
from typing import Any, AsyncGenerator, Dict, List, Optional, Tuple

from sqlalchemy import or_
from sqlalchemy.orm import Session

from ai.llm_factory import LLMFactory
from core.exceptions import BizException
from core.settings import settings
from db_models.db_models import (
    Conversation,
    DataSource,
    DocumentChunk,
    File,
    KnowledgeBase,
    Message,
    TableMetadata,
    Text2SQLQuery,
    WorkflowExecution,
)
from db_models.schemas import AgentChatRequest
from services.config_service import ConfigService
from services.audit_service import AuditService
from services.rag_service import RAGService
from services.text2sql_service import Text2SQLService
from services.kb_service import KBService
from services.permission_service import PermissionService
from services.wiki_service import WikiService


class AgentService:
    """Unified Agent orchestration service."""

    TEXT2SQL_MESSAGE_PREFIX = "__AGENT_TEXT2SQL_RESULT__"

    @staticmethod
    def classify_intent(req: AgentChatRequest) -> str:
        """Route by explicit user choice first, then lightweight heuristics."""
        if req.force_intent:
            return req.force_intent

        text = req.message.lower()
        sql_keywords = (
            "sql", "select", "from", "where", "数据库", "数据源", "数据表",
            "表结构", "字段", "查询", "统计", "汇总", "报表", "订单",
            "销量", "销售额", "用户数", "记录数", "同比", "环比",
            "商品", "产品", "客户", "用户", "会员", "库存", "价格",
            "金额", "数量", "列表", "明细", "展示", "显示", "列出",
            "筛选", "过滤", "包含", "含有", "大于", "小于", "等于",
            "最近", "今天", "昨天", "本月", "本周", "排行", "排名",
        )
        rag_keywords = (
            "知识库", "文档", "资料", "文件", "材料", "根据材料", "依据",
            "引用", "总结文档", "这份文档", "上传的", "原文", "出处",
        )
        wiki_keywords = (
            "wiki", "百科", "术语", "词条", "定义", "制度", "流程", "规范", "标准",
            "规定", "规章", "政策", "办法", "假期", "放假", "休假", "年假",
            "婚假", "产假", "病假", "调休", "请假", "审批",
        )

        if req.data_source_id is not None and any(keyword in text for keyword in sql_keywords):
            return "text2sql"
        if any(keyword in text for keyword in wiki_keywords):
            return "wiki"
        if req.kb_id is not None and any(keyword in text for keyword in rag_keywords):
            return "rag"
        if req.kb_id is not None:
            return "rag"
        return "chat"

    @staticmethod
    def build_execution_plan(req: AgentChatRequest, intent: str) -> Dict[str, Any]:
        """Build a fast, user-visible plan before slow capability execution starts."""
        step_map = {
            "wiki": [
                {"key": "route", "label": "理解问题", "tool": "Planner", "status": "completed"},
                {"key": "wiki_search", "label": "检索 Wiki 条目", "tool": "Wiki", "status": "pending"},
                {"key": "synthesize", "label": "基于 Wiki 汇总回答", "tool": "Synthesizer", "status": "pending"},
            ],
            "rag": [
                {"key": "route", "label": "理解问题", "tool": "Planner", "status": "completed"},
                {"key": "retrieve", "label": "检索知识库片段", "tool": "RAG", "status": "pending"},
                {"key": "synthesize", "label": "基于文档生成回答", "tool": "Synthesizer", "status": "pending"},
            ],
            "text2sql": [
                {"key": "route", "label": "理解问题", "tool": "Planner", "status": "completed"},
                {"key": "select_schema", "label": "选择候选表和字段", "tool": "Text2SQL", "status": "pending"},
                {"key": "query", "label": "生成并执行 SQL", "tool": "Text2SQL", "status": "pending"},
                {"key": "present", "label": "展示查询结果", "tool": "Presenter", "status": "pending"},
            ],
            "chat": [
                {"key": "route", "label": "理解问题", "tool": "Planner", "status": "completed"},
                {"key": "no_data", "label": "检查可用数据依据", "tool": "Guard", "status": "pending"},
            ],
        }
        return {
            "mode": "single_step",
            "intent": intent if intent != "chat" else "no_data",
            "summary": "已完成路线规划，正在按步骤执行。",
            "steps": step_map.get(intent, step_map["chat"]),
            "resources": {
                "kb_id": req.kb_id,
                "data_source_id": req.data_source_id,
            },
        }

    @staticmethod
    def build_collaboration_plan(
        req: AgentChatRequest,
        has_accessible_kb: bool = False,
        routed_intent: Optional[str] = None,
        route_evidence: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        text = req.message.lower()
        needs_text2sql = any(
            keyword in text
            for keyword in (
                "查询", "统计", "展示", "显示", "列出", "数据", "商品", "订单",
                "数量", "金额", "价格", "销量", "报表", "排行", "排名",
            )
        ) and req.data_source_id is not None
        needs_wiki = any(
            keyword in text
            for keyword in (
                "制度", "流程", "规范", "规定", "政策", "办法", "wiki", "放假",
                "年假", "审批", "标准", "定义",
            )
        )
        needs_rag = any(
            keyword in text
            for keyword in ("知识库", "文档", "资料", "文件", "材料", "依据", "引用", "根据")
        ) and (req.kb_id is not None or has_accessible_kb)

        capabilities = []
        explicit_capabilities = []
        if needs_wiki:
            explicit_capabilities.append("wiki")
        if needs_rag:
            explicit_capabilities.append("rag")
        if needs_text2sql:
            explicit_capabilities.append("text2sql")
        if len(explicit_capabilities) > 1:
            capabilities = explicit_capabilities
        elif routed_intent in ("wiki", "rag", "text2sql"):
            capabilities = [routed_intent]
        else:
            capabilities = explicit_capabilities
        if not capabilities and routed_intent in ("wiki", "rag", "text2sql"):
            capabilities = [routed_intent]
        if not capabilities and (req.kb_id is not None or has_accessible_kb):
            capabilities = ["rag"]
        if not capabilities:
            intent = AgentService.classify_intent(req)
            capabilities = [intent] if intent != "chat" else ["no_data"]

        is_multi = len([item for item in capabilities if item in ("wiki", "rag", "text2sql")]) > 1
        steps = [{"key": "plan", "label": "规划执行路线", "tool": "Planner", "status": "completed"}]
        for capability in capabilities:
            if capability == "wiki":
                steps.append({"key": "wiki", "label": "检索 Wiki 知识", "tool": "Wiki", "status": "pending"})
            elif capability == "rag":
                steps.append({"key": "rag", "label": "检索知识库文档", "tool": "RAG", "status": "pending"})
            elif capability == "text2sql":
                steps.append({"key": "text2sql", "label": "查询结构化数据", "tool": "Text2SQL", "status": "pending"})
            else:
                steps.append({"key": "no_data", "label": "检查可用数据依据", "tool": "Guard", "status": "pending"})
        if is_multi:
            steps.append({"key": "synthesize", "label": "综合多路结果", "tool": "Synthesizer", "status": "pending"})

        return {
            "mode": "multi_step" if is_multi else "single_step",
            "intent": "collaboration" if is_multi else capabilities[0],
            "capabilities": capabilities,
            "summary": "已完成路线规划，正在按步骤执行。",
            "steps": steps,
            "resources": {
                "kb_id": req.kb_id,
                "data_source_id": req.data_source_id,
            },
            "route_evidence": route_evidence or {},
        }

    @staticmethod
    def _text2sql_source_info(db: Session, data_source_id: Optional[int], result: Dict[str, Any]) -> Dict[str, Any]:
        ds = db.query(DataSource).filter(DataSource.id == data_source_id).first() if data_source_id else None
        selection_trace = result.get("selection_trace") or {}
        candidate_tables = selection_trace.get("candidate_tables") or []
        return {
            "data_source_id": data_source_id,
            "data_source_name": ds.name if ds else None,
            "db_type": ds.db_type if ds else None,
            "database": ds.database if ds else None,
            "tables": candidate_tables[:5],
        }

    @staticmethod
    def _text2sql_references(db: Session, data_source_id: Optional[int], result: Dict[str, Any]) -> List[Dict[str, Any]]:
        source = AgentService._text2sql_source_info(db, data_source_id, result)
        result_payload = result.get("result") or {}
        table_names = [item.get("table_name") for item in source.get("tables", []) if item.get("table_name")]
        snippet_parts = [
            f"数据库：{source.get('database') or '-'}",
            f"行数：{result_payload.get('row_count', 0)}",
        ]
        if table_names:
            snippet_parts.append(f"候选表：{', '.join(table_names[:5])}")
        return [
            {
                "index": 1,
                "source_label": "Text2SQL",
                "title": "结构化数据查询",
                "data_source_id": source.get("data_source_id"),
                "data_source_name": source.get("data_source_name"),
                "db_type": source.get("db_type"),
                "database": source.get("database"),
                "tables": source.get("tables", []),
                "table_names": table_names,
                "heading_path": result.get("sql"),
                "snippet": "；".join(snippet_parts),
            }
        ]

    @staticmethod
    def _encode_text2sql_message(db: Session, data_source_id: Optional[int], question: str, result: Dict[str, Any]) -> str:
        payload = {
            "type": "text2sql",
            "question": question,
            "query_id": result.get("query_id"),
            "sql": result.get("sql"),
            "summary": result.get("summary") or "",
            "result": result.get("result"),
            "schema_info": result.get("schema_info"),
            "selection_trace": result.get("selection_trace") or {},
            "execution_time_ms": result.get("execution_time_ms"),
            "source": AgentService._text2sql_source_info(db, data_source_id, result),
        }
        return AgentService.TEXT2SQL_MESSAGE_PREFIX + json.dumps(payload, ensure_ascii=False, default=str)

    @staticmethod
    def _text2sql_display_message(result: Dict[str, Any]) -> str:
        row_count = (result.get("result") or {}).get("row_count")
        if row_count is not None:
            return f"智能问数已完成，共查询到 {row_count} 条记录。"
        return "智能问数已完成。"

    @staticmethod
    def _text2sql_failure_message(exc: Exception) -> str:
        raw = str(exc)
        lower = raw.lower()
        if any(key in lower for key in ("connect", "connection", "timeout", "refused", "pymysql", "operationalerror")):
            reason = "数据源暂时无法连接，或查询执行超时。"
        elif "llm" in lower or "model" in lower or "api" in lower:
            reason = "模型调用失败，请检查当前启用的模型配置是否可用。"
        elif "权限" in raw or "permission" in lower or "forbidden" in lower:
            reason = "当前账号没有访问该数据源的权限。"
        else:
            reason = "数据源查询执行失败。"
        return (
            "我不能基于当前数据源完成这次回答。\n\n"
            f"原因：{reason}\n\n"
            "你可以先在“智能问数”或“模型配置”里测试数据源连接；连接恢复后，再重新提问即可。"
        )

    @staticmethod
    def _get_llm_config(db: Session, user_id: int) -> dict:
        config = ConfigService.get_llm_config(db, user_id, "llm")
        if config:
            return config
        return {
            "provider": settings.LLM_PROVIDER,
            "model_name": settings.LLM_MODEL,
            "api_key": settings.LLM_API_KEY,
            "base_url": settings.LLM_BASE_URL,
            "max_tokens": settings.LLM_MAX_TOKENS,
            "temperature": settings.LLM_TEMPERATURE,
            "timeout": settings.LLM_TIMEOUT,
        }

    @staticmethod
    def _get_embedding_config(db: Session, user_id: int) -> dict:
        config = ConfigService.get_llm_config(db, user_id, "embedding")
        if config:
            return config
        return {
            "provider": settings.EMBEDDING_PROVIDER,
            "model_name": settings.EMBEDDING_MODEL,
            "api_key": settings.EMBEDDING_API_KEY,
            "base_url": settings.EMBEDDING_BASE_URL,
        }

    @staticmethod
    def _attach_default_resources(db: Session, user_id: int, req: AgentChatRequest) -> AgentChatRequest:
        """Attach first permitted resources for this user when caller omits them."""
        if req.kb_id is not None:
            PermissionService.require_read(db, user_id, PermissionService.KNOWLEDGE_BASE, req.kb_id)
        if req.data_source_id is None:
            sources = Text2SQLService.list_data_sources(db, user_id)
            if sources:
                source_ids = [source.id for source in sources]
                recent_success = (
                    db.query(Text2SQLQuery.data_source_id)
                    .filter(
                        Text2SQLQuery.user_id == user_id,
                        Text2SQLQuery.status == "success",
                        Text2SQLQuery.data_source_id.in_(source_ids),
                    )
                    .order_by(Text2SQLQuery.created_at.desc())
                    .first()
                )
                req.data_source_id = recent_success[0] if recent_success else sources[0].id
        else:
            PermissionService.require_read(db, user_id, PermissionService.DATA_SOURCE, req.data_source_id)
        return req

    @staticmethod
    def _has_accessible_kb(db: Session, user_id: int) -> bool:
        return bool(KBService.list_kbs(db, user_id))

    @staticmethod
    def _query_terms(text: str) -> List[str]:
        raw = str(text or "").lower()
        english = re.findall(r"[a-z0-9_][a-z0-9_\-]{1,}", raw)
        chinese = re.findall(r"[\u4e00-\u9fff]{2,}", raw)
        windows: List[str] = []
        for item in chinese:
            for size in (2, 3, 4):
                windows.extend(item[i:i + size] for i in range(0, max(len(item) - size + 1, 0)))
        stop_words = {
            "一下", "介绍", "简单", "帮我", "请问", "解释", "说明", "这个", "那个",
            "一下llamaindex", "什么", "怎么", "如何", "哪些", "一下吗",
        }
        terms = [term.strip("-_") for term in english + chinese + windows]
        return [term for term in dict.fromkeys(terms) if len(term) >= 2 and term not in stop_words][:16]

    @staticmethod
    def _term_filters(terms: List[str], *columns) -> List[Any]:
        filters = []
        for term in terms:
            pattern = f"%{term}%"
            filters.extend(column.ilike(pattern) for column in columns)
        return filters

    @staticmethod
    def _accessible_kb_ids(db: Session, user_id: int, kb_id: Optional[int]) -> List[int]:
        if kb_id is not None:
            PermissionService.require_read(db, user_id, PermissionService.KNOWLEDGE_BASE, kb_id)
            return [kb_id]
        return [item["id"] for item in KBService.list_kbs(db, user_id)]

    @staticmethod
    def _score_rag_route(db: Session, user_id: int, req: AgentChatRequest, terms: List[str]) -> Tuple[float, Dict[str, Any]]:
        kb_ids = AgentService._accessible_kb_ids(db, user_id, req.kb_id)
        if not kb_ids:
            return 0.0, {"available": False, "kb_count": 0}

        score = 0.18
        evidence: Dict[str, Any] = {"available": True, "kb_count": len(kb_ids), "matched_files": 0, "matched_chunks": 0}
        if any(word in req.message for word in ("知识库", "文档", "资料", "文件", "材料", "引用", "依据", "根据")):
            score += 0.25

        if terms:
            file_filters = AgentService._term_filters(terms, File.file_name)
            matched_files = (
                db.query(File.id)
                .filter(File.kb_id.in_(kb_ids), File.status == "finished", or_(*file_filters))
                .limit(5)
                .all()
                if file_filters else []
            )
            chunk_filters = AgentService._term_filters(terms, DocumentChunk.content, DocumentChunk.heading_path)
            matched_chunks = (
                db.query(DocumentChunk.id)
                .join(File, DocumentChunk.file_id == File.id)
                .filter(File.kb_id.in_(kb_ids), File.status == "finished", or_(*chunk_filters))
                .limit(8)
                .all()
                if chunk_filters else []
            )
            evidence["matched_files"] = len(matched_files)
            evidence["matched_chunks"] = len(matched_chunks)
            if matched_files:
                score += 0.48
            if matched_chunks:
                score += min(0.36, len(matched_chunks) * 0.08)

        return min(score, 1.0), evidence

    @staticmethod
    def _score_wiki_route(db: Session, user_id: int, req: AgentChatRequest, terms: List[str]) -> Tuple[float, Dict[str, Any]]:
        text = req.message
        score = 0.0
        evidence: Dict[str, Any] = {"matched_entries": 0}
        if any(word in text for word in ("制度", "流程", "规范", "规定", "政策", "办法", "放假", "休假", "年假", "审批", "词条", "术语", "wiki", "Wiki")):
            score += 0.35
        try:
            matches = WikiService.search_for_agent(db, user_id, text, limit=3)
        except Exception:
            db.rollback()
            matches = []
        evidence["matched_entries"] = len(matches)
        if matches:
            best_score = float(matches[0].get("retrieval_score") or 0)
            evidence["best_score"] = best_score
            score += 0.35 + min(best_score, 0.25)
        return min(score, 1.0), evidence

    @staticmethod
    def _score_text2sql_route(db: Session, user_id: int, req: AgentChatRequest, terms: List[str]) -> Tuple[float, Dict[str, Any]]:
        sources = Text2SQLService.list_data_sources(db, user_id)
        if not sources:
            return 0.0, {"available": False, "data_source_count": 0}

        source_ids = [source.id for source in sources]
        score = 0.12
        text = req.message
        evidence: Dict[str, Any] = {"available": True, "data_source_count": len(source_ids), "matched_metadata": 0}
        if any(word in text for word in ("查询", "统计", "汇总", "报表", "展示", "显示", "列出", "排行", "排名", "多少", "数量", "金额", "销量")):
            score += 0.35

        if terms:
            metadata_filters = AgentService._term_filters(
                terms,
                TableMetadata.table_name,
                TableMetadata.column_name,
                TableMetadata.comment,
            )
            matched_metadata = (
                db.query(TableMetadata.id)
                .filter(
                    TableMetadata.data_source_id.in_(source_ids),
                    TableMetadata.user_id == user_id,
                    or_(*metadata_filters),
                )
                .limit(8)
                .all()
                if metadata_filters else []
            )
            evidence["matched_metadata"] = len(matched_metadata)
            if matched_metadata:
                score += min(0.42, len(matched_metadata) * 0.09)

        return min(score, 1.0), evidence

    @staticmethod
    def _route_agent(db: Session, user_id: int, req: AgentChatRequest) -> Dict[str, Any]:
        base_intent = AgentService.classify_intent(req)
        if req.force_intent:
            return {"intent": base_intent, "base_intent": base_intent, "scores": {}, "evidence": {"forced": True}}

        terms = AgentService._query_terms(req.message)
        scores: Dict[str, float] = {}
        evidence: Dict[str, Any] = {"terms": terms, "base_intent": base_intent}
        scores["rag"], evidence["rag"] = AgentService._score_rag_route(db, user_id, req, terms)
        scores["wiki"], evidence["wiki"] = AgentService._score_wiki_route(db, user_id, req, terms)
        scores["text2sql"], evidence["text2sql"] = AgentService._score_text2sql_route(db, user_id, req, terms)

        if base_intent in scores:
            scores[base_intent] = min(1.0, scores[base_intent] + 0.22)

        ordered = sorted(scores.items(), key=lambda item: item[1], reverse=True)
        top_intent, top_score = ordered[0] if ordered else ("chat", 0.0)
        second_score = ordered[1][1] if len(ordered) > 1 else 0.0

        if top_score >= 0.42:
            intent = top_intent
        elif scores.get("rag", 0.0) > 0:
            intent = "rag"
        else:
            intent = "chat"

        # If a knowledge document has direct evidence, do not let broad Wiki words steal the route.
        if scores.get("rag", 0.0) >= 0.55 and scores.get("wiki", 0.0) - scores.get("rag", 0.0) < 0.18:
            intent = "rag"
        if scores.get("text2sql", 0.0) >= 0.62 and scores.get("text2sql", 0.0) >= second_score - 0.08:
            intent = "text2sql"

        return {
            "intent": intent,
            "base_intent": base_intent,
            "scores": {key: round(value, 3) for key, value in scores.items()},
            "evidence": evidence,
        }

    @staticmethod
    def _route_agent_intent(db: Session, user_id: int, req: AgentChatRequest) -> str:
        return AgentService._route_agent(db, user_id, req)["intent"]

    @staticmethod
    def _text2sql_candidate_source_ids(db: Session, user_id: int, preferred_id: Optional[int]) -> List[int]:
        sources = Text2SQLService.list_data_sources(db, user_id)
        ordered_ids: List[int] = []
        if preferred_id is not None:
            ordered_ids.append(preferred_id)
        recent_rows = (
            db.query(Text2SQLQuery.data_source_id)
            .filter(
                Text2SQLQuery.user_id == user_id,
                Text2SQLQuery.status == "success",
                Text2SQLQuery.data_source_id.isnot(None),
            )
            .order_by(Text2SQLQuery.created_at.desc())
            .limit(5)
            .all()
        )
        for row in recent_rows:
            if row[0] not in ordered_ids:
                ordered_ids.append(row[0])
        for source in sources:
            if source.id not in ordered_ids:
                ordered_ids.append(source.id)
        return [source_id for source_id in ordered_ids if any(source.id == source_id for source in sources)]

    @staticmethod
    def _conversation_to_dict(conversation: Conversation) -> Dict[str, Any]:
        return {
            "id": conversation.id,
            "title": conversation.title or f"会话 {conversation.id}",
            "kb_id": conversation.kb_id,
            "conversation_type": conversation.conversation_type,
            "created_at": conversation.created_at.isoformat() if conversation.created_at else None,
        }

    @staticmethod
    def _get_or_create_conversation(
        db: Session,
        user_id: int,
        conversation_id: Optional[int],
        kb_id: Optional[int] = None,
        conversation_type: str = "agent",
    ) -> Conversation:
        if conversation_id:
            conversation = db.query(Conversation).filter(
                Conversation.id == conversation_id,
                Conversation.user_id == user_id,
                Conversation.conversation_type == conversation_type,
            ).first()
            if conversation:
                return conversation

        conversation = Conversation(user_id=user_id, kb_id=kb_id, conversation_type=conversation_type, title=None)
        db.add(conversation)
        db.commit()
        db.refresh(conversation)
        return conversation

    @staticmethod
    def create_conversation(
        db: Session,
        user_id: int,
        kb_id: Optional[int] = None,
        title: Optional[str] = None,
        conversation_type: str = "agent",
    ) -> Dict[str, Any]:
        conversation = Conversation(user_id=user_id, kb_id=kb_id, conversation_type=conversation_type, title=title)
        db.add(conversation)
        db.commit()
        db.refresh(conversation)
        return AgentService._conversation_to_dict(conversation)

    @staticmethod
    def list_conversations(
        db: Session,
        user_id: int,
        page: int = 1,
        page_size: int = 20,
        conversation_type: str = "agent",
    ) -> Dict[str, Any]:
        query = db.query(Conversation).filter(
            Conversation.user_id == user_id,
            Conversation.conversation_type == conversation_type,
        )
        total = query.count()
        conversations = (
            query.order_by(Conversation.created_at.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
            .all()
        )
        return {
            "total": total,
            "page": page,
            "page_size": page_size,
            "items": [AgentService._conversation_to_dict(item) for item in conversations],
        }

    @staticmethod
    def list_messages(db: Session, conversation_id: int, user_id: int) -> List[Dict[str, Any]]:
        return RAGService.list_messages(db, conversation_id, user_id)

    @staticmethod
    def delete_conversation(db: Session, conversation_id: int, user_id: int) -> None:
        RAGService.delete_conversation(db, conversation_id, user_id)

    @staticmethod
    def _save_message(db: Session, conversation_id: int, role: str, content: str) -> Message:
        message = Message(conversation_id=conversation_id, role=role, content=content)
        db.add(message)
        db.commit()
        db.refresh(message)
        return message

    @staticmethod
    def _maybe_update_title(db: Session, conversation: Conversation, user_text: str) -> None:
        if conversation.title:
            return
        normalized = " ".join(user_text.split())
        conversation.title = normalized[:28] if normalized else f"璁 {conversation.id}"
        db.commit()

    @staticmethod
    def _create_run(
        db: Session,
        user_id: int,
        conversation_id: Optional[int],
        workflow_type: str,
        state: Optional[Dict[str, Any]] = None,
    ) -> Optional[WorkflowExecution]:
        run = WorkflowExecution(
            user_id=user_id,
            conversation_id=conversation_id,
            workflow_type=workflow_type,
            graph_state=state or {},
            node_executions=[],
            status="running",
        )
        try:
            db.add(run)
            db.commit()
            db.refresh(run)
            return run
        except Exception as exc:
            db.rollback()
            print(f"[Agent trace disabled] {exc}", flush=True)
            return None

    @staticmethod
    def _finish_run(
        db: Session,
        run: Optional[WorkflowExecution],
        status: str,
        started_at: float,
        final_output: Optional[str] = None,
        nodes: Optional[List[Dict[str, Any]]] = None,
        state: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        elapsed_ms = int((perf_counter() - started_at) * 1000)
        trace = {
            "run_id": run.id if run else None,
            "module": run.workflow_type if run else (state or {}).get("intent"),
            "status": status,
            "elapsed_ms": elapsed_ms,
            "nodes": nodes or [],
            **(state or {}),
        }
        if not run:
            return trace

        try:
            run.status = status
            run.final_output = final_output
            run.execution_time_ms = elapsed_ms
            run.node_executions = nodes or []
            if state is not None:
                run.graph_state = state
            run.updated_at = datetime.now()
            db.commit()
        except Exception as exc:
            db.rollback()
            print(f"[Agent trace save failed] {exc}", flush=True)
        return trace

    @staticmethod
    def _record_audit(
        db: Session,
        user_id: int,
        intent: str,
        conversation_id: Optional[int],
        trace: Dict[str, Any],
        kb_id: Optional[int] = None,
        data_source_id: Optional[int] = None,
    ) -> None:
        AuditService.record(
            db,
            user_id=user_id,
            resource_type="conversation",
            resource_id=conversation_id,
            action="agent.run",
            metadata={
                "intent": intent,
                "run_id": trace.get("run_id"),
                "kb_id": kb_id,
                "data_source_id": data_source_id,
                "elapsed_ms": trace.get("elapsed_ms"),
            },
        )

    @staticmethod
    def _run_wiki_step(db: Session, user_id: int, query: str) -> Dict[str, Any]:
        entries = WikiService.search_for_agent(db, user_id, query, limit=4)
        references = []
        contexts = []
        for index, item in enumerate(entries):
            entry_id = item.get("id")
            content = item.get("content") or item.get("matched_chunk") or item.get("snippet") or item.get("summary") or ""
            if entry_id:
                try:
                    entry = WikiService.get_entry(db, user_id, entry_id)
                    entry_dict = WikiService.entry_to_dict(entry, include_content=True, is_owner=entry.user_id == user_id)
                    content = entry_dict.get("content") or content
                    item = {**item, **entry_dict}
                except Exception:
                    pass
            references.append({
                "index": index + 1,
                "entry_id": item.get("id"),
                "title": item.get("title"),
                "file_name": item.get("title"),
                "snippet": (content or item.get("summary") or "")[:600],
                "source_label": "Wiki",
            })
            contexts.append(f"[Wiki {index + 1}] {item.get('title')}\n{(content or '')[:2000]}")
        return {
            "tool": "wiki",
            "status": "completed" if contexts else "empty",
            "answer": "\n\n".join(contexts),
            "references": references,
            "matched": len(contexts),
        }

    @staticmethod
    def _run_rag_step(db: Session, user_id: int, req: AgentChatRequest) -> Dict[str, Any]:
        allowed_kb_ids = RAGService._allowed_kb_ids(db, user_id, req.kb_id)
        pipeline = RAGService._build_pipeline(
            AgentService._get_llm_config(db, user_id),
            AgentService._get_embedding_config(db, user_id),
        )
        result = pipeline.run(
            db=db,
            query=req.message,
            kb_id=req.kb_id,
            allowed_kb_ids=allowed_kb_ids,
            retrieve_top_k=pipeline.DEFAULT_RETRIEVE_TOP_K,
            rerank_top_k=pipeline.DEFAULT_RERANK_TOP_K,
            history=[],
            answer_style=RAGService._pick_answer_style(0),
        )
        return {
            "tool": "rag",
            "status": "completed" if result.get("references") else "empty",
            "answer": result.get("answer") or "",
            "references": result.get("references", []),
            "context": result.get("context") or "",
            "quality": result.get("quality"),
        }

    @staticmethod
    def _run_text2sql_step(db: Session, user_id: int, req: AgentChatRequest) -> Dict[str, Any]:
        candidate_source_ids = AgentService._text2sql_candidate_source_ids(db, user_id, req.data_source_id)
        if not candidate_source_ids:
            return {"tool": "text2sql", "status": "empty", "answer": "没有可用数据源。"}
        llm_config = AgentService._get_llm_config(db, user_id)
        last_error = None
        for source_id in candidate_source_ids:
            try:
                result = Text2SQLService.query(
                    db=db,
                    user_id=user_id,
                    data_source_id=source_id,
                    natural_language=req.message,
                    llm_config=llm_config,
                )
                rows = (result.get("result") or {}).get("rows") or []
                return {
                    "tool": "text2sql",
                    "status": "completed",
                    "answer": AgentService._text2sql_display_message(result),
                    "text2sql": result,
                    "data_source_id": source_id,
                    "row_count": len(rows),
                    "references": AgentService._text2sql_references(db, source_id, result),
                }
            except Exception as exc:
                db.rollback()
                last_error = exc
        return {
            "tool": "text2sql",
            "status": "failed",
            "answer": AgentService._text2sql_failure_message(last_error or BizException("智能问数执行失败")),
            "error_type": last_error.__class__.__name__ if last_error else "BizException",
        }

    @staticmethod
    def _synthesize_collaboration_answer(
        db: Session,
        user_id: int,
        question: str,
        step_results: List[Dict[str, Any]],
    ) -> str:
        llm_config = AgentService._get_llm_config(db, user_id)
        client = LLMFactory.create_client(
            provider=llm_config.get("provider", "openai"),
            api_key=llm_config.get("api_key"),
            base_url=llm_config.get("base_url"),
            timeout=llm_config.get("timeout", 180),
        )
        evidence = []
        for item in step_results:
            if item.get("tool") == "text2sql":
                text2sql = item.get("text2sql") or {}
                result = text2sql.get("result") or {}
                evidence.append(
                    f"[Text2SQL]\nSQL: {text2sql.get('sql')}\n行数: {result.get('row_count')}\n结果预览: {str((result.get('rows') or [])[:20])[:3000]}"
                )
            else:
                evidence.append(f"[{item.get('tool')}]\n{(item.get('answer') or item.get('context') or '')[:3000]}")
        messages = [
            {
                "role": "system",
                "content": (
                    "你是企业 Agent 的最终汇总器。只能基于给定的工具结果回答，不能补充外部事实。"
                    "如果工具结果不足，要明确说明缺口。回答要先给结论，再给依据。"
                ),
            },
            {"role": "user", "content": f"用户问题：{question}\n\n工具结果：\n\n" + "\n\n".join(evidence)},
        ]
        response = LLMFactory.chat(
            client,
            model=llm_config.get("model_name", settings.LLM_MODEL),
            messages=messages,
            temperature=0.2,
            max_tokens=llm_config.get("max_tokens", 4096),
        )
        return response.choices[0].message.content

    @staticmethod
    def _chat_llm(db: Session, user_id: int, req: AgentChatRequest) -> Dict[str, Any]:
        started_at = perf_counter()
        conversation = AgentService._get_or_create_conversation(
            db, user_id, req.conversation_id, req.kb_id, req.conversation_type,
        )
        run = AgentService._create_run(
            db,
            user_id,
            conversation.id,
            "chat",
            {"intent": "chat", "kb_id": req.kb_id, "data_source_id": req.data_source_id},
        )
        AgentService._save_message(db, conversation.id, "user", req.message)
        AgentService._maybe_update_title(db, conversation, req.message)

        llm_config = AgentService._get_llm_config(db, user_id)
        client = LLMFactory.create_client(
            provider=llm_config.get("provider", "openai"),
            api_key=llm_config.get("api_key"),
            base_url=llm_config.get("base_url"),
            timeout=llm_config.get("timeout", 180),
        )

        messages = [
            {
                "role": "system",
                "content": (
                    "你是企业级 Agent 助手。请直接、准确地回答用户问题；当信息不足时说明假设。"
                    "如果用户要求查询、展示、统计业务数据，而当前没有工具调用结果，必须说明需要使用智能问数或数据源，"
                    "不能编造数据库查询结果、商品列表、订单数据或价格。"
                ),
            },
            {"role": "user", "content": req.message},
        ]
        response = LLMFactory.chat(
            client,
            model=llm_config.get("model_name", settings.LLM_MODEL),
            messages=messages,
            temperature=llm_config.get("temperature", 0.7),
            max_tokens=llm_config.get("max_tokens", 4096),
        )
        answer = response.choices[0].message.content
        AgentService._save_message(db, conversation.id, "assistant", answer)
        trace = AgentService._finish_run(
            db,
            run,
            "completed",
            started_at,
            final_output=answer,
            nodes=[
                {"name": "router", "status": "completed", "output": "chat"},
                {"name": "llm", "status": "completed", "model": llm_config.get("model_name")},
            ],
            state={"intent": "chat", "model": llm_config.get("model_name")},
        )
        AgentService._record_audit(db, user_id, "chat", conversation.id, trace)

        return {
            "intent": "chat",
            "conversation_id": conversation.id,
            "message": answer,
            "references": [],
            "trace": trace,
        }

    @staticmethod
    def _answer_no_data(
        db: Session,
        user_id: int,
        req: AgentChatRequest,
        started_at: Optional[float] = None,
    ) -> Dict[str, Any]:
        started_at = started_at or perf_counter()
        conversation = AgentService._get_or_create_conversation(
            db, user_id, req.conversation_id, req.kb_id, req.conversation_type,
        )
        run = AgentService._create_run(
            db,
            user_id,
            conversation.id,
            "no_data",
            {"intent": "no_data", "kb_id": req.kb_id, "data_source_id": req.data_source_id},
        )
        AgentService._save_message(db, conversation.id, "user", req.message)
        AgentService._maybe_update_title(db, conversation, req.message)
        answer = (
            "我不能基于当前可访问的数据回答这个问题。\n\n"
            "智能问答只会基于已授权的 Wiki、知识库文档或数据源结果回答；"
            "当前问题没有被可靠识别到可用数据来源。你可以换成更明确的查询表达，"
            "例如包含“查询/统计/列出/展示/根据知识库/根据 Wiki”等信息，或先补充对应数据。"
        )
        AgentService._save_message(db, conversation.id, "assistant", answer)
        trace = AgentService._finish_run(
            db,
            run,
            "completed",
            started_at,
            final_output=answer,
            nodes=[
                {"name": "router", "status": "completed", "output": "no_data"},
                {"name": "policy", "status": "completed", "output": "agent_no_plain_chat"},
            ],
            state={"intent": "no_data", "reason": "no_reliable_data_source"},
        )
        AgentService._record_audit(db, user_id, "no_data", conversation.id, trace)
        return {
            "intent": "no_data",
            "conversation_id": conversation.id,
            "message": answer,
            "references": [],
            "trace": trace,
        }

    @staticmethod
    def _chat_wiki(
        db: Session,
        user_id: int,
        req: AgentChatRequest,
        started_at: Optional[float] = None,
    ) -> Dict[str, Any]:
        started_at = started_at or perf_counter()
        conversation = AgentService._get_or_create_conversation(
            db, user_id, req.conversation_id, req.kb_id, req.conversation_type,
        )
        run = AgentService._create_run(
            db,
            user_id,
            conversation.id,
            "wiki",
            {"intent": "wiki"},
        )
        AgentService._save_message(db, conversation.id, "user", req.message)
        AgentService._maybe_update_title(db, conversation, req.message)

        entries = WikiService.search_for_agent(db, user_id, req.message, limit=5)
        full_entries: List[Dict[str, Any]] = []
        for item in entries:
            entry_id = item.get("id")
            if not entry_id:
                continue
            try:
                entry = WikiService.get_entry(db, user_id, entry_id)
                full_entries.append(WikiService.entry_to_dict(entry, include_content=True, is_owner=entry.user_id == user_id))
            except Exception:
                full_entries.append(item)

        references = [
            {
                "index": index + 1,
                "entry_id": item.get("id"),
                "title": item.get("title"),
                "file_name": item.get("title"),
                "summary": item.get("summary"),
                "snippet": (item.get("summary") or item.get("content") or item.get("snippet") or "")[:600],
                "source_label": "Wiki",
            }
            for index, item in enumerate(full_entries)
        ]

        if not full_entries:
            answer = "我没有在当前账号可访问的 Wiki 知识中找到足够相关的条目。可以在 Wiki 页面搜索确认条目是否已发布，或者在问题中加上更明确的关键词，例如“放假制度”“年假制度”。"
            nodes = [
                {"name": "router", "status": "completed", "output": "wiki"},
                {"name": "wiki_search", "status": "completed", "matched": 0},
            ]
        else:
            context = "\n\n".join(
                [
                    f"[{idx + 1}] {item.get('title')}\n摘要：{item.get('summary') or ''}\n正文：{(item.get('content') or item.get('snippet') or '')[:4000]}"
                    for idx, item in enumerate(full_entries)
                ]
            )
            llm_config = AgentService._get_llm_config(db, user_id)
            client = LLMFactory.create_client(
                provider=llm_config.get("provider", "openai"),
                api_key=llm_config.get("api_key"),
                base_url=llm_config.get("base_url"),
                timeout=llm_config.get("timeout", 180),
            )
            messages = [
                {
                    "role": "system",
                    "content": (
                        "你是企业 Wiki 知识助手。只基于给定 Wiki 条目回答，不能擅自补充外部法律或常识。"
                        "如果 Wiki 条目没有覆盖用户问题，要明确说明缺口。引用条目时使用 [1]、[2] 这样的编号。"
                    ),
                },
                {"role": "user", "content": f"用户问题：{req.message}\n\n可用 Wiki 条目：\n{context}"},
            ]
            response = LLMFactory.chat(
                client,
                model=llm_config.get("model_name", settings.LLM_MODEL),
                messages=messages,
                temperature=llm_config.get("temperature", 0.3),
                max_tokens=llm_config.get("max_tokens", 4096),
            )
            answer = response.choices[0].message.content
            nodes = [
                {"name": "router", "status": "completed", "output": "wiki"},
                {"name": "wiki_search", "status": "completed", "matched": len(full_entries)},
                {"name": "llm", "status": "completed", "model": llm_config.get("model_name")},
            ]

        AgentService._save_message(db, conversation.id, "assistant", answer)
        trace = AgentService._finish_run(
            db,
            run,
            "completed",
            started_at,
            final_output=answer,
            nodes=nodes,
            state={"intent": "wiki", "wiki_entry_count": len(full_entries)},
        )
        AgentService._record_audit(db, user_id, "wiki", conversation.id, trace)

        return {
            "intent": "wiki",
            "conversation_id": conversation.id,
            "message": answer,
            "references": references,
            "trace": trace,
        }

    @staticmethod
    def chat(db: Session, user_id: int, req: AgentChatRequest) -> Dict[str, Any]:
        started_at = perf_counter()
        if req.conversation_type == "agent":
            req = AgentService._attach_default_resources(db, user_id, req)
            route_info = AgentService._route_agent(db, user_id, req)
            intent = route_info["intent"]
        else:
            intent = AgentService.classify_intent(req)
            route_info = {"intent": intent, "evidence": {}, "scores": {}}

        if intent == "text2sql":
            conversation = AgentService._get_or_create_conversation(
                db, user_id, req.conversation_id, req.kb_id, req.conversation_type,
            )
            candidate_source_ids = AgentService._text2sql_candidate_source_ids(db, user_id, req.data_source_id)
            if not candidate_source_ids:
                raise BizException("智能问数需要先配置一个可用数据源")
            run = AgentService._create_run(
                db,
                user_id,
                conversation.id,
                "text2sql",
                {"intent": intent, "data_source_id": req.data_source_id, "candidate_data_source_ids": candidate_source_ids},
            )
            AgentService._save_message(db, conversation.id, "user", req.message)
            AgentService._maybe_update_title(db, conversation, req.message)
            result = None
            used_data_source_id: Optional[int] = None
            last_exc: Optional[Exception] = None
            attempt_nodes: List[Dict[str, Any]] = []
            llm_config = AgentService._get_llm_config(db, user_id)
            for source_id in candidate_source_ids:
                try:
                    result = Text2SQLService.query(
                        db=db,
                        user_id=user_id,
                        data_source_id=source_id,
                        natural_language=req.message,
                        llm_config=llm_config,
                    )
                    used_data_source_id = source_id
                    req.data_source_id = source_id
                    attempt_nodes.append(
                        {"name": "text2sql_source", "status": "completed", "data_source_id": source_id}
                    )
                    break
                except Exception as exc:
                    db.rollback()
                    last_exc = exc
                    attempt_nodes.append(
                        {
                            "name": "text2sql_source",
                            "status": "failed",
                            "data_source_id": source_id,
                            "error_type": exc.__class__.__name__,
                        }
                    )
            if result is None:
                answer = AgentService._text2sql_failure_message(last_exc or BizException("智能问数执行失败"))
                AgentService._save_message(db, conversation.id, "assistant", answer)
                trace = AgentService._finish_run(
                    db,
                    run,
                    "failed",
                    started_at,
                    final_output=answer,
                    nodes=[
                        {"name": "router", "status": "completed", "output": "text2sql"},
                        *attempt_nodes,
                    ],
                    state={
                        "intent": "text2sql",
                        "data_source_id": req.data_source_id,
                        "candidate_data_source_ids": candidate_source_ids,
                        "error_type": last_exc.__class__.__name__ if last_exc else "BizException",
                    },
                )
                AgentService._record_audit(
                    db,
                    user_id,
                    "text2sql",
                    conversation.id,
                    trace,
                    data_source_id=req.data_source_id,
                )
                return {
                    "intent": "text2sql",
                    "conversation_id": conversation.id,
                    "message": answer,
                    "references": [],
                    "trace": trace,
                }
            display_answer = AgentService._text2sql_display_message(result)
            text2sql_references = AgentService._text2sql_references(db, used_data_source_id or req.data_source_id, result)
            stored_answer = AgentService._encode_text2sql_message(db, used_data_source_id or req.data_source_id, req.message, result)
            AgentService._save_message(db, conversation.id, "assistant", stored_answer)
            trace = AgentService._finish_run(
                db,
                run,
                "completed",
                started_at,
                final_output=display_answer,
                nodes=[
                    {"name": "router", "status": "completed", "output": "text2sql"},
                    *attempt_nodes,
                    {"name": "schema", "status": "completed"},
                    {"name": "sql_generation", "status": "completed"},
                    {"name": "sql_execution", "status": "completed"},
                ],
                state={
                    "intent": "text2sql",
                    "data_source_id": used_data_source_id or req.data_source_id,
                    "candidate_data_source_ids": candidate_source_ids,
                    "sql": result.get("sql"),
                },
            )
            AgentService._record_audit(
                db,
                user_id,
                "text2sql",
                conversation.id,
                trace,
                data_source_id=used_data_source_id or req.data_source_id,
            )
            return {
                "intent": "text2sql",
                "conversation_id": conversation.id,
                "message": display_answer,
                "sql": result.get("sql"),
                "summary": result.get("summary") or "",
                "result": result.get("result"),
                "schema_info": result.get("schema_info"),
                "text2sql": {
                    "question": req.message,
                    "query_id": result.get("query_id"),
                    "sql": result.get("sql"),
                    "summary": result.get("summary") or "",
                    "result": result.get("result"),
                    "schema_info": result.get("schema_info"),
                    "selection_trace": result.get("selection_trace") or {},
                    "execution_time_ms": result.get("execution_time_ms"),
                    "source": AgentService._text2sql_source_info(db, used_data_source_id or req.data_source_id, result),
                },
                "references": text2sql_references,
                "trace": trace,
            }

        if intent == "rag":
            run = AgentService._create_run(
                db,
                user_id,
                req.conversation_id,
                "rag",
                {"intent": intent, "kb_id": req.kb_id, "route": route_info},
            )
            result = RAGService.chat(
                db=db,
                user_id=user_id,
                query=req.message,
                conversation_id=req.conversation_id,
                kb_id=req.kb_id,
                llm_config=AgentService._get_llm_config(db, user_id),
                embedding_config=AgentService._get_embedding_config(db, user_id),
            )
            if run and run.conversation_id is None:
                run.conversation_id = result["conversation_id"]
                db.commit()
            conversation = db.query(Conversation).filter(
                Conversation.id == result["conversation_id"],
                Conversation.user_id == user_id,
            ).first()
            if conversation:
                AgentService._maybe_update_title(db, conversation, req.message)
            trace = AgentService._finish_run(
                db,
                run,
                "completed",
                started_at,
                final_output=result["answer"],
                nodes=[
                    {"name": "router", "status": "completed", "output": "rag"},
                    {"name": "retrieval", "status": "completed", "references": len(result.get("references", []))},
                    {"name": "llm", "status": "completed"},
                ],
                state={"intent": "rag", "kb_id": req.kb_id, "route": route_info},
            )
            AgentService._record_audit(
                db,
                user_id,
                "rag",
                result["conversation_id"],
                trace,
                kb_id=req.kb_id,
            )
            return {
                "intent": "rag",
                "conversation_id": result["conversation_id"],
                "message": result["answer"],
                "references": result.get("references", []),
                "trace": trace,
            }

        if intent == "wiki":
            return AgentService._chat_wiki(db, user_id, req, started_at)

        if req.conversation_type == "agent":
            return AgentService._answer_no_data(db, user_id, req, started_at)

        return AgentService._chat_llm(db, user_id, req)

    @staticmethod
    async def chat_stream(
        db: Session,
        user_id: int,
        req: AgentChatRequest,
    ) -> AsyncGenerator[Dict[str, Any], None]:
        started_at = perf_counter()
        if req.conversation_type == "agent":
            req = AgentService._attach_default_resources(db, user_id, req)
        else:
            req.kb_id = None
            req.data_source_id = None
        route_info = AgentService._route_agent(db, user_id, req) if req.conversation_type == "agent" else {
            "intent": AgentService.classify_intent(req),
            "evidence": {},
            "scores": {},
        }
        intent = route_info["intent"]
        has_accessible_kb = AgentService._has_accessible_kb(db, user_id) if req.conversation_type == "agent" else False
        plan = AgentService.build_collaboration_plan(
            req,
            has_accessible_kb,
            routed_intent=intent,
            route_evidence={"scores": route_info.get("scores"), "evidence": route_info.get("evidence")},
        ) if req.conversation_type == "agent" else AgentService.build_execution_plan(req, intent)
        yield {
            "type": "plan",
            "content": "",
            "done": False,
            "intent": plan.get("intent") or intent,
            "plan": plan,
            "conversation_id": req.conversation_id,
        }

        if req.conversation_type == "agent" and plan.get("mode") == "multi_step":
            conversation = AgentService._get_or_create_conversation(
                db, user_id, req.conversation_id, req.kb_id, req.conversation_type,
            )
            run = AgentService._create_run(
                db,
                user_id,
                conversation.id,
                "collaboration",
                {"intent": "collaboration", "plan": plan},
            )
            AgentService._save_message(db, conversation.id, "user", req.message)
            AgentService._maybe_update_title(db, conversation, req.message)
            step_results: List[Dict[str, Any]] = []
            references: List[Dict[str, Any]] = []

            def _mark_step(key: str, status: str) -> Dict[str, Any]:
                for step in plan.get("steps", []):
                    if step.get("key") == key:
                        step["status"] = status
                return plan

            for capability in plan.get("capabilities", []):
                if capability not in ("wiki", "rag", "text2sql"):
                    continue
                yield {"type": "plan", "intent": "collaboration", "plan": _mark_step(capability, "running"), "done": False}
                if capability == "wiki":
                    result = AgentService._run_wiki_step(db, user_id, req.message)
                elif capability == "rag":
                    result = AgentService._run_rag_step(db, user_id, req)
                else:
                    result = AgentService._run_text2sql_step(db, user_id, req)
                step_results.append(result)
                references.extend(result.get("references", []) or [])
                yield {
                    "type": "plan",
                    "intent": "collaboration",
                    "plan": _mark_step(capability, "completed" if result.get("status") == "completed" else result.get("status", "completed")),
                    "done": False,
                }

            yield {"type": "plan", "intent": "collaboration", "plan": _mark_step("synthesize", "running"), "done": False}
            answer = AgentService._synthesize_collaboration_answer(db, user_id, req.message, step_results)
            AgentService._save_message(db, conversation.id, "assistant", answer)
            trace = AgentService._finish_run(
                db,
                run,
                "completed",
                started_at,
                final_output=answer,
                nodes=[
                    {"name": "planner", "status": "completed", "mode": "multi_step"},
                    *[
                        {"name": item.get("tool"), "status": item.get("status"), "row_count": item.get("row_count")}
                        for item in step_results
                    ],
                    {"name": "synthesizer", "status": "completed"},
                ],
                state={"intent": "collaboration", "plan": plan},
            )
            AgentService._record_audit(db, user_id, "collaboration", conversation.id, trace)
            yield {"type": "delta", "content": answer, "done": False}
            yield {
                "type": "done",
                "content": "",
                "done": True,
                "intent": "collaboration",
                "conversation_id": conversation.id,
                "trace": trace,
                "references": references,
                "plan": _mark_step("synthesize", "completed"),
            }
            return

        if intent == "rag":
            conversation = AgentService._get_or_create_conversation(
                db, user_id, req.conversation_id, req.kb_id, req.conversation_type,
            )
            run = AgentService._create_run(
                db,
                user_id,
                conversation.id,
                "rag",
                {"intent": intent, "kb_id": req.kb_id, "route": route_info},
            )
            full_answer = ""
            rag_metadata: Dict[str, Any] = {}
            async for delta in RAGService.chat_stream(
                db=db,
                user_id=user_id,
                query=req.message,
                conversation_id=conversation.id,
                kb_id=req.kb_id,
                llm_config=AgentService._get_llm_config(db, user_id),
                embedding_config=AgentService._get_embedding_config(db, user_id),
                metadata=rag_metadata,
            ):
                full_answer += delta
                yield {"type": "delta", "content": delta, "done": False}

            AgentService._maybe_update_title(db, conversation, req.message)
            trace = AgentService._finish_run(
                db,
                run,
                "completed",
                started_at,
                final_output=full_answer,
                nodes=[
                    {"name": "router", "status": "completed", "output": "rag"},
                    {
                        "name": "retrieval",
                        "status": "completed",
                        "retrieved_count": rag_metadata.get("retrieved_count"),
                        "reranked_count": rag_metadata.get("reranked_count"),
                        "sources": rag_metadata.get("retrieval_sources", []),
                    },
                    {"name": "llm_stream", "status": "completed"},
                ],
                state={"intent": "rag", "kb_id": req.kb_id, "route": route_info},
            )
            AgentService._record_audit(db, user_id, "rag", conversation.id, trace, kb_id=req.kb_id)
            yield {
                "type": "done",
                "content": "",
                "done": True,
                "intent": "rag",
                "conversation_id": conversation.id,
                "trace": trace,
                "references": rag_metadata.get("references", []),
            }
            return

        if intent == "wiki":
            result = AgentService._chat_wiki(db, user_id, req, started_at)
            yield {
                "type": "delta",
                "content": result.get("message") or "Wiki 查询已完成。",
                "done": False,
            }
            yield {
                "type": "done",
                "content": "",
                "done": True,
                "intent": "wiki",
                "conversation_id": result.get("conversation_id"),
                "trace": result.get("trace"),
                "references": result.get("references", []),
            }
            return

        if intent == "text2sql":
            result = AgentService.chat(db, user_id, req)
            yield {
                "type": "delta",
                "content": result.get("message") or "查询已完成。",
                "done": False,
            }
            yield {
                "type": "done",
                "content": "",
                "done": True,
                "intent": "text2sql",
                "conversation_id": result.get("conversation_id"),
                "trace": result.get("trace"),
                "sql": result.get("sql"),
                "summary": result.get("summary"),
                "result": result.get("result"),
                "schema_info": result.get("schema_info"),
                "text2sql": result.get("text2sql"),
                "references": result.get("references", []),
            }
            return

        if req.conversation_type == "agent":
            result = AgentService._answer_no_data(db, user_id, req, started_at)
            yield {
                "type": "delta",
                "content": result.get("message") or "我不能基于当前可访问的数据回答这个问题。",
                "done": False,
            }
            yield {
                "type": "done",
                "content": "",
                "done": True,
                "intent": "no_data",
                "conversation_id": result.get("conversation_id"),
                "trace": result.get("trace"),
                "references": result.get("references", []),
            }
            return

        conversation = AgentService._get_or_create_conversation(
            db, user_id, req.conversation_id, req.kb_id, req.conversation_type,
        )
        run = AgentService._create_run(
            db,
            user_id,
            conversation.id,
            "chat",
            {"intent": "chat", "kb_id": req.kb_id, "data_source_id": req.data_source_id},
        )
        AgentService._save_message(db, conversation.id, "user", req.message)
        AgentService._maybe_update_title(db, conversation, req.message)

        llm_config = AgentService._get_llm_config(db, user_id)
        client = LLMFactory.create_async_client(
            provider=llm_config.get("provider", "openai"),
            api_key=llm_config.get("api_key"),
            base_url=llm_config.get("base_url"),
            timeout=llm_config.get("timeout", 180),
        )
        messages = [
            {
                "role": "system",
                "content": "你是企业级 Agent 助手。请直接、准确地回答用户问题；当信息不足时说明假设。",
            },
            {"role": "user", "content": req.message},
        ]

        full_answer = ""
        async for delta in LLMFactory.achat_stream(
            client,
            model=llm_config.get("model_name", settings.LLM_MODEL),
            messages=messages,
            temperature=llm_config.get("temperature", 0.7),
            max_tokens=llm_config.get("max_tokens", 4096),
        ):
            full_answer += delta
            yield {"type": "delta", "content": delta, "done": False}

        AgentService._save_message(db, conversation.id, "assistant", full_answer)
        trace = AgentService._finish_run(
            db,
            run,
            "completed",
            started_at,
            final_output=full_answer,
            nodes=[
                {"name": "router", "status": "completed", "output": "chat"},
                {"name": "llm_stream", "status": "completed", "model": llm_config.get("model_name")},
            ],
            state={"intent": "chat", "model": llm_config.get("model_name")},
        )
        AgentService._record_audit(db, user_id, "chat", conversation.id, trace)
        yield {
            "type": "done",
            "content": "",
            "done": True,
            "intent": "chat",
            "conversation_id": conversation.id,
            "trace": trace,
        }


