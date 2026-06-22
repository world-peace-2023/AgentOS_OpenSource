"""
RAG 问答 API
包含：文档解析、向量化、相似度检索、智能问答等
"""
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from typing import Optional

from utils.db import get_db
from core.middleware import get_current_user
from core.response import success, fail
from core.settings import settings
from db_models.schemas import ChatRequest, BaseResponse
from services.rag_service import RAGService
from services.config_service import ConfigService
from services.permission_service import PermissionService

router = APIRouter(prefix="/rag", tags=["智能对话"])


def _get_llm_config(db: Session, user_id: int) -> dict:
    """获取用户 LLM 配置，未配置则使用环境变量默认值"""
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


def _get_embedding_config(db: Session, user_id: int) -> dict:
    """获取用户 Embedding 配置，未配置则使用环境变量默认值"""
    config = ConfigService.get_llm_config(db, user_id, "embedding")
    if config:
        return config
    return {
        "provider": settings.EMBEDDING_PROVIDER,
        "model_name": settings.EMBEDDING_MODEL,
        "api_key": settings.EMBEDDING_API_KEY,
        "base_url": settings.EMBEDDING_BASE_URL,
    }


@router.post("/chat", summary="RAG智能问答")
def rag_chat(
    req: ChatRequest,
    db: Session = Depends(get_db),
    current_user_id: int = Depends(get_current_user),
):
    PermissionService.require_menu(db, current_user_id, "agent")
    """
    基于知识库的智能问答
    - 支持绑定知识库进行 RAG 检索增强
    - 支持多轮对话（通过 conversation_id）
    """
    llm_config = _get_llm_config(db, current_user_id)
    embedding_config = _get_embedding_config(db, current_user_id)

    result = RAGService.chat(
        db=db,
        user_id=current_user_id,
        query=req.message,
        conversation_id=req.conversation_id,
        kb_id=req.kb_id,
        llm_config=llm_config,
        embedding_config=embedding_config,
    )

    return success(
        data={
            "conversation_id": result["conversation_id"],
            "message": result["answer"],
            "references": result.get("references", []),
            "diagnostics": result.get("diagnostics", {}),
            "quality": result.get("quality", {}),
        },
        msg="回答生成成功",
    )


@router.post("/chat/stream", summary="RAG流式问答(SSE)")
async def rag_chat_stream(
    req: ChatRequest,
    db: Session = Depends(get_db),
    current_user_id: int = Depends(get_current_user),
):
    PermissionService.require_menu(db, current_user_id, "agent")
    """
    基于知识库的流式智能问答（Server-Sent Events）
    - 逐字返回 AI 回复
    """
    import json
    from fastapi.responses import StreamingResponse

    llm_config = _get_llm_config(db, current_user_id)
    embedding_config = _get_embedding_config(db, current_user_id)

    async def event_generator():
        try:
            metadata = {}
            async for delta in RAGService.chat_stream(
                db=db,
                user_id=current_user_id,
                query=req.message,
                conversation_id=req.conversation_id,
                kb_id=req.kb_id,
                llm_config=llm_config,
                embedding_config=embedding_config,
                metadata=metadata,
            ):
                yield f"data: {json.dumps({'content': delta, 'done': False})}\n\n"
            yield f"data: {json.dumps({'content': '', 'done': True, 'references': metadata.get('references', []), 'diagnostics': metadata.get('diagnostics', {}), 'quality': metadata.get('quality', {})})}\n\n"
        except Exception as e:
            print(f"[SSE 流式接口错误] {str(e)}", flush=True)
            yield f"data: {json.dumps({'content': f'[错误: {str(e)}]', 'done': True})}\n\n"

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
    )


@router.post("/conversations", summary="创建新对话")
def create_conversation(
    kb_id: Optional[int] = None,
    db: Session = Depends(get_db),
    current_user_id: int = Depends(get_current_user),
):
    """创建一个新的空对话会话"""
    PermissionService.require_menu(db, current_user_id, "agent")
    conversation = RAGService.create_conversation(db, current_user_id, kb_id)
    return success(
        data={
            "id": conversation.id,
            "title": conversation.title,
            "kb_id": conversation.kb_id,
            "created_at": conversation.created_at.isoformat() if conversation.created_at else None,
        },
        msg="创建成功",
    )


@router.get("/conversations", summary="对话历史列表")
def list_conversations(
    page: int = 1,
    page_size: int = 20,
    db: Session = Depends(get_db),
    current_user_id: int = Depends(get_current_user),
):
    """获取当前用户的对话历史列表"""
    PermissionService.require_menu(db, current_user_id, "agent")
    result = RAGService.list_conversations(db, current_user_id, page, page_size)
    return success(data=result, msg="获取成功")


@router.get("/conversations/{conversation_id}/messages", summary="对话消息列表")
def list_messages(
    conversation_id: int,
    db: Session = Depends(get_db),
    current_user_id: int = Depends(get_current_user),
):
    """获取指定对话的所有消息"""
    PermissionService.require_menu(db, current_user_id, "agent")
    messages = RAGService.list_messages(db, conversation_id, current_user_id)
    return success(data={"messages": messages}, msg="获取成功")


@router.delete("/conversations/{conversation_id}", summary="删除对话")
def delete_conversation(
    conversation_id: int,
    db: Session = Depends(get_db),
    current_user_id: int = Depends(get_current_user),
):
    """删除指定对话及其所有消息"""
    PermissionService.require_menu(db, current_user_id, "agent")
    RAGService.delete_conversation(db, conversation_id, current_user_id)
    return success(msg="删除成功")
