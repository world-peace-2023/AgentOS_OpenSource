"""
RAG 问答服务
封装 RAG 管道的业务逻辑，处理对话历史、上下文管理等
"""
from datetime import datetime
from difflib import SequenceMatcher
from functools import lru_cache
import random
import re
from typing import List, Optional, Dict, Any, Tuple
from sqlalchemy.orm import Session

from core.exceptions import NotFoundException
from db_models.db_models import Conversation, Message
from ai.llm_factory import LLMFactory
from ai.rag_pipeline import RAGPipeline
from ai.langgraph_workflow import WorkflowExecutor
from services.kb_service import KBService
from services.permission_service import PermissionService

# 多轮对话摘要策略
MAX_FULL_ROUNDS = 4          # 保留最近 N 轮完整对话
SUMMARY_TRIGGER_ROUNDS = 10  # 总轮数超过该值才触发摘要
SUMMARY_REFRESH_ROUNDS = 5   # 次摘距离上要后新增超过该轮数则重新摘要


@lru_cache(maxsize=16)
def _cached_rag_pipeline(
    llm_provider: str,
    llm_model: str,
    embedding_provider: str,
    embedding_model: str,
    llm_api_key: Optional[str],
    llm_base_url: Optional[str],
    embedding_api_key: Optional[str],
    embedding_base_url: Optional[str],
) -> RAGPipeline:
    return RAGPipeline(
        llm_provider=llm_provider,
        llm_model=llm_model,
        embedding_provider=embedding_provider,
        embedding_model=embedding_model,
        llm_api_key=llm_api_key,
        llm_base_url=llm_base_url,
        embedding_api_key=embedding_api_key,
        embedding_base_url=embedding_base_url,
    )


class RAGService:
    """RAG 问答服务"""

    ANSWER_STYLES = (
        "先用一句话概括核心定位，再用 3 个短点说明主要能力和适用场景。",
        "先从使用场景切入，再解释核心能力，最后补一句能力边界。",
        "按“是什么 / 能做什么 / 适合什么时候用”的结构回答，语气像给同事解释。",
        "先讲它解决的问题，再讲检索、索引和工作流等能力，最后给出简短总结。",
    )

    @staticmethod
    def _get_history_messages(db: Session, conversation_id: int, exclude_last_n: int = 1) -> List[Dict[str, str]]:
        """获取对话历史消息，默认排除最后 N 条（当前轮次）"""
        messages = db.query(Message).filter(
            Message.conversation_id == conversation_id
        ).order_by(Message.created_at.asc()).all()
        if exclude_last_n > 0:
            messages = messages[:-exclude_last_n]
        return [
            {"role": m.role, "content": m.content}
            for m in messages
            if m.role in ("user", "assistant") and m.content
        ]

    @staticmethod
    def _normalize_question(text: str) -> str:
        """Normalize a question so repeated asks do not cause answer replay."""
        return "".join(re.findall(r"[0-9a-zA-Z\u4e00-\u9fff]+", str(text or "").lower()))

    @staticmethod
    def _is_similar_question(left: str, right: str) -> bool:
        left_norm = RAGService._normalize_question(left)
        right_norm = RAGService._normalize_question(right)
        if not left_norm or not right_norm:
            return False
        if left_norm == right_norm:
            return True
        if len(left_norm) < 4 or len(right_norm) < 4:
            return False
        ratio = SequenceMatcher(None, left_norm, right_norm).ratio()
        if ratio >= 0.86:
            return True
        short_text, long_text = sorted((left_norm, right_norm), key=len)
        return len(short_text) >= 6 and short_text in long_text and len(short_text) / len(long_text) >= 0.72

    @staticmethod
    def _filter_repeated_query_history(
        history: List[Dict[str, str]],
        query: str,
    ) -> Tuple[List[Dict[str, str]], int]:
        """
        Remove previous same-question turns before building the RAG prompt.

        Otherwise the model sees the last identical answer in conversation
        history and naturally repeats it, even with a higher temperature.
        """
        filtered: List[Dict[str, str]] = []
        repeated_query_count = 0
        skip_next_assistant = False

        for item in history:
            role = item.get("role")
            content = item.get("content") or ""
            if skip_next_assistant and role == "assistant":
                skip_next_assistant = False
                continue
            if skip_next_assistant and role != "assistant":
                skip_next_assistant = False

            if role == "user" and RAGService._is_similar_question(content, query):
                repeated_query_count += 1
                skip_next_assistant = True
                continue

            filtered.append(item)

        return filtered, repeated_query_count

    @staticmethod
    def _pick_answer_style(repeated_query_count: int) -> str:
        if repeated_query_count:
            style_pool = RAGService.ANSWER_STYLES[1:] or RAGService.ANSWER_STYLES
            style = style_pool[random.randrange(len(style_pool))]
        else:
            style = RAGService.ANSWER_STYLES[random.randrange(len(RAGService.ANSWER_STYLES))]
        if repeated_query_count:
            return (
                f"{style} 这是同一问题的再次提问，必须换一种开头和段落组织，"
                "不要照搬上一轮回答，也不要只是替换少量词。"
            )
        return style

    @staticmethod
    def _build_summary_prompt(history: List[Dict[str, str]]) -> str:
        """构建摘要生成 Prompt"""
        lines = []
        for msg in history:
            role_label = "用户" if msg["role"] == "user" else "AI"
            lines.append(f"{role_label}：{msg['content']}")
        dialog_text = "\n".join(lines)
        return (
            "请对以下多轮对话进行简要摘要，提取用户的核心问题、关键需求和AI给出的重要结论。"
            "控制在300字以内，使用中文：\n\n"
            f"{dialog_text}\n\n"
            "摘要："
        )

    @staticmethod
    def _generate_summary_sync(
        history: List[Dict[str, str]],
        pipeline: RAGPipeline,
    ) -> str:
        """同步调用 LLM 生成摘要"""
        prompt = RAGService._build_summary_prompt(history)
        try:
            response = LLMFactory.chat(
                pipeline.llm_client,
                model=pipeline.llm_model,
                messages=[{"role": "user", "content": prompt}],
                max_tokens=512,
                temperature=0.3,
            )
            return response.choices[0].message.content.strip()
        except Exception as e:
            print(f"[摘要生成失败] {e}")
            # 降级：直接拼接早期对话的前200字
            texts = [f"{m['content'][:100]}" for m in history]
            return "；".join(texts)[:300]

    @staticmethod
    async def _generate_summary_async(
        history: List[Dict[str, str]],
        async_client,
        llm_model: str,
    ) -> str:
        """异步调用 LLM 生成摘要"""
        prompt = RAGService._build_summary_prompt(history)
        try:
            response = await LLMFactory.achat(
                async_client,
                model=llm_model,
                messages=[{"role": "user", "content": prompt}],
                max_tokens=512,
                temperature=0.3,
            )
            return response.choices[0].message.content.strip()
        except Exception as e:
            print(f"[摘要生成失败] {e}")
            texts = [f"{m['content'][:100]}" for m in history]
            return "；".join(texts)[:300]

    @staticmethod
    def _compress_history_sync(
        db: Session,
        history: List[Dict[str, str]],
        conversation: Conversation,
        pipeline: RAGPipeline,
    ) -> List[Dict[str, str]]:
        """
        历史压缩：超长时生成摘要，保留最近 MAX_FULL_ROUNDS 轮完整对话
        """
        total_rounds = len(history) // 2
        if total_rounds <= MAX_FULL_ROUNDS:
            return history
        if total_rounds <= SUMMARY_TRIGGER_ROUNDS:
            return history

        early_history = history[: -(MAX_FULL_ROUNDS * 2)]
        recent_history = history[-(MAX_FULL_ROUNDS * 2):]

        cached_summary = conversation.history_summary
        rounds_since_summary = total_rounds - (len(early_history) // 2)

        # 缓存有效且未过期
        if cached_summary and rounds_since_summary <= SUMMARY_REFRESH_ROUNDS:
            return [{"role": "user", "content": f"【历史摘要】{cached_summary}"}] + recent_history

        # 在线问答优先响应速度：没有可复用摘要时，先只带最近几轮，避免本次请求额外调用一次模型生成摘要。
        return recent_history

    @staticmethod
    async def _compress_history_async(
        db: Session,
        history: List[Dict[str, str]],
        conversation: Conversation,
        async_client,
        llm_model: str,
    ) -> List[Dict[str, str]]:
        """
        异步版历史压缩：超长时生成摘要，保留最近 MAX_FULL_ROUNDS 轮完整对话
        """
        total_rounds = len(history) // 2
        if total_rounds <= MAX_FULL_ROUNDS:
            return history
        if total_rounds <= SUMMARY_TRIGGER_ROUNDS:
            return history

        early_history = history[: -(MAX_FULL_ROUNDS * 2)]
        recent_history = history[-(MAX_FULL_ROUNDS * 2):]

        cached_summary = conversation.history_summary
        rounds_since_summary = total_rounds - (len(early_history) // 2)

        if cached_summary and rounds_since_summary <= SUMMARY_REFRESH_ROUNDS:
            return [{"role": "user", "content": f"【历史摘要】{cached_summary}"}] + recent_history

        # 在线问答优先响应速度：没有可复用摘要时，先只带最近几轮，避免本次请求额外调用一次模型生成摘要。
        return recent_history

    @staticmethod
    def chat(
        db: Session,
        user_id: int,
        query: str,
        conversation_id: Optional[int] = None,
        kb_id: Optional[int] = None,
        llm_config: Optional[dict] = None,
        embedding_config: Optional[dict] = None,
    ) -> Dict[str, Any]:
        """执行 RAG 问答（非流式）"""
        allowed_kb_ids = RAGService._allowed_kb_ids(db, user_id, kb_id)
        conversation = RAGService._get_or_create_conversation(db, user_id, conversation_id, kb_id)

        user_msg = Message(conversation_id=conversation.id, role="user", content=query)
        db.add(user_msg)
        db.commit()

        # 获取历史上下文（排除刚保存的当前用户消息）
        history = RAGService._get_history_messages(db, conversation.id, exclude_last_n=1)

        pipeline = RAGService._build_pipeline(llm_config, embedding_config)
        # 超长历史自动摘要压缩
        history = RAGService._compress_history_sync(db, history, conversation, pipeline)
        history, repeated_query_count = RAGService._filter_repeated_query_history(history, query)
        answer_style = RAGService._pick_answer_style(repeated_query_count)

        result = WorkflowExecutor.run_rag(
            query=query, user_id=user_id, kb_id=kb_id,
            rag_pipeline=pipeline, db=db, history=history, allowed_kb_ids=allowed_kb_ids,
            answer_style=answer_style,
        )

        ai_msg = Message(
            conversation_id=conversation.id,
            role="assistant",
            content=result["answer"],
        )
        db.add(ai_msg)
        db.commit()

        return {
            "conversation_id": conversation.id,
            "answer": result["answer"],
            "references": result.get("references", []),
            "diagnostics": result.get("diagnostics", {}),
            "quality": result.get("quality", {}),
        }

    @staticmethod
    async def chat_stream(
        db: Session,
        user_id: int,
        query: str,
        conversation_id: Optional[int] = None,
        kb_id: Optional[int] = None,
        llm_config: Optional[dict] = None,
        embedding_config: Optional[dict] = None,
        metadata: Optional[Dict[str, Any]] = None,
    ):
        """执行 RAG 流式问答（SSE）"""
        allowed_kb_ids = RAGService._allowed_kb_ids(db, user_id, kb_id)
        # 创建对话
        conversation = RAGService._get_or_create_conversation(db, user_id, conversation_id, kb_id)
        # 构建用户消息
        user_msg = Message(conversation_id=conversation.id, role="user", content=query)
        db.add(user_msg)
        db.commit()

        # 获取历史上下文（排除刚保存的当前用户消息）
        history = RAGService._get_history_messages(db, conversation.id, exclude_last_n=1)

        # 构建RAG 管道
        pipeline = RAGService._build_pipeline(llm_config, embedding_config)

        # 构建LLM 客户端
        async_client = LLMFactory.create_async_client(
            provider=llm_config.get("provider", "openai") if llm_config else "openai",
            api_key=llm_config.get("api_key") if llm_config else None,
            base_url=llm_config.get("base_url") if llm_config else None,
        )
        # 获取LLM 模型名称
        model = llm_config.get("model_name", "gpt-4o") if llm_config else "gpt-4o"

        # 超长历史自动摘要压缩
        history = await RAGService._compress_history_async(db, history, conversation, async_client, model)
        history, repeated_query_count = RAGService._filter_repeated_query_history(history, query)
        answer_style = RAGService._pick_answer_style(repeated_query_count)

        full_answer = ""
        stream_metadata: Dict[str, Any] = metadata if metadata is not None else {}
        stream_metadata["repeated_query_count"] = repeated_query_count
        stream_metadata["answer_style"] = answer_style
        async for delta in WorkflowExecutor.run_rag_stream(
            query=query, user_id=user_id, kb_id=kb_id,
            rag_pipeline=pipeline, llm_async_client=async_client,
            llm_model=model, db=db, history=history, metadata=stream_metadata,
            allowed_kb_ids=allowed_kb_ids,
            answer_style=answer_style,
        ):
            full_answer += delta
            yield delta

        ai_msg = Message(
            conversation_id=conversation.id,
            role="assistant",
            content=full_answer,
        )
        db.add(ai_msg)
        db.commit()

    @staticmethod
    def create_conversation(
        db: Session, user_id: int, kb_id: Optional[int] = None,
    ) -> Conversation:
        """创建一个新的空对话会话"""
        conversation = Conversation(user_id=user_id, kb_id=kb_id, title=None)
        db.add(conversation)
        db.commit()
        db.refresh(conversation)
        return conversation

    @staticmethod
    def list_conversations(
        db: Session, user_id: int, page: int = 1, page_size: int = 20,
    ) -> dict:
        """获取对话列表"""
        query = db.query(Conversation).filter(Conversation.user_id == user_id)
        total = query.count()
        conversations = query.order_by(Conversation.created_at.desc()).offset((page - 1) * page_size).limit(page_size).all()

        return {
            "total": total,
            "page": page,
            "page_size": page_size,
            "items": [
                {
                    "id": c.id,
                    "title": c.title or f"对话 {c.id}",
                    "kb_id": c.kb_id,
                    "created_at": c.created_at.isoformat() if c.created_at else None,
                }
                for c in conversations
            ],
        }

    @staticmethod
    def list_messages(db: Session, conversation_id: int, user_id: int) -> List[dict]:
        """获取对话消息列表"""
        conversation = db.query(Conversation).filter(
            Conversation.id == conversation_id, Conversation.user_id == user_id,
        ).first()
        if not conversation:
            raise NotFoundException("对话不存在")

        messages = db.query(Message).filter(
            Message.conversation_id == conversation_id
        ).order_by(Message.created_at.asc()).all()

        return [
            {
                "id": m.id,
                "role": m.role,
                "content": m.content,
                "used_tokens": m.used_tokens,
                "created_at": m.created_at.isoformat() if m.created_at else None,
            }
            for m in messages
        ]

    @staticmethod
    def delete_conversation(db: Session, conversation_id: int, user_id: int) -> None:
        """删除对话"""
        conversation = db.query(Conversation).filter(
            Conversation.id == conversation_id, Conversation.user_id == user_id,
        ).first()
        if not conversation:
            raise NotFoundException("对话不存在")
        db.delete(conversation)
        db.commit()

    @staticmethod
    def _get_or_create_conversation(
        db: Session, user_id: int, conversation_id: Optional[int], kb_id: Optional[int],
    ) -> Conversation:
        """获取现有对话或创建新对话"""
        if conversation_id:
            conversation = db.query(Conversation).filter(
                Conversation.id == conversation_id, Conversation.user_id == user_id,
            ).first()
            if conversation:
                return conversation

        conversation = Conversation(user_id=user_id, kb_id=kb_id, title=None)
        db.add(conversation)
        db.commit()
        db.refresh(conversation)
        return conversation

    @staticmethod
    def _allowed_kb_ids(db: Session, user_id: int, kb_id: Optional[int]) -> List[int]:
        if kb_id is not None:
            PermissionService.require_read(db, user_id, PermissionService.KNOWLEDGE_BASE, kb_id)
            return [kb_id]
        return [item["id"] for item in KBService.list_kbs(db, user_id)]

    @staticmethod
    def _build_pipeline(
        llm_config: Optional[dict] = None,
        embedding_config: Optional[dict] = None,
    ) -> RAGPipeline:
        """根据配置构建 RAG 管道，LLM 和 Embedding 分开配置"""
        if llm_config is None:
            llm_config = {}
        if embedding_config is None:
            embedding_config = {}
        llm_provider = llm_config.get("provider", "openai")
        llm_model = llm_config.get("model_name", "gpt-4o")
        embedding_provider = embedding_config.get("provider", llm_provider)
        embedding_model = embedding_config.get("model_name", "text-embedding-3-large")
        return _cached_rag_pipeline(
            llm_provider,
            llm_model,
            embedding_provider,
            embedding_model,
            llm_config.get("api_key"),
            llm_config.get("base_url"),
            embedding_config.get("api_key"),
            embedding_config.get("base_url"),
        )
