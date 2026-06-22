"""
Unified Agent API.

The Agent endpoint is the product-facing entry: conversation, orchestration,
streaming response, and execution trace all live here.
"""
import json
import logging
from typing import Optional

from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from core.middleware import get_current_user
from core.response import success
from db_models.schemas import AgentChatRequest
from services.agent_service import AgentService
from services.permission_service import PermissionService
from utils.db import get_db

logger = logging.getLogger("api.agent")

router = APIRouter(prefix="/agent", tags=["Agent 工作台"])


def _require_conversation_permission(db: Session, user_id: int, conversation_type: str = "agent") -> None:
    key = "chat" if conversation_type == "chat" else "agent"
    PermissionService.require_menu(db, user_id, key)


def _require_any_conversation_permission(db: Session, user_id: int) -> None:
    if PermissionService.can_access_menu(db, user_id, "agent") or PermissionService.can_access_menu(db, user_id, "chat"):
        return
    PermissionService.require_menu(db, user_id, "agent")


def _require_request_permission(db: Session, user_id: int, req: AgentChatRequest) -> None:
    _require_conversation_permission(db, user_id, req.conversation_type)
    if req.force_intent == "text2sql" or req.data_source_id:
        PermissionService.require_menu(db, user_id, "text2sql")
    if req.force_intent == "wiki":
        PermissionService.require_menu(db, user_id, "wiki")


@router.post("/chat", summary="Agent 对话")
def agent_chat(
    req: AgentChatRequest,
    db: Session = Depends(get_db),
    current_user_id: int = Depends(get_current_user),
):
    _require_request_permission(db, current_user_id, req)
    result = AgentService.chat(db, current_user_id, req)
    return success(data=result, msg="Agent 回复成功")


@router.post("/chat/stream", summary="Agent 流式对话")
async def agent_chat_stream(
    req: AgentChatRequest,
    db: Session = Depends(get_db),
    current_user_id: int = Depends(get_current_user),
):
    _require_request_permission(db, current_user_id, req)

    async def event_generator():
        try:
            async for event in AgentService.chat_stream(db, current_user_id, req):
                payload = event if isinstance(event, dict) else {"type": "delta", "content": event, "done": False}
                yield f"data: {json.dumps(payload, ensure_ascii=False)}\n\n"
        except Exception as exc:
            logger.exception("Agent stream failed")
            payload = {
                "type": "error",
                "content": "智能问答执行失败，请稍后重试；如果问题涉及数据查询，请先确认模型配置和数据源连接可用。",
                "done": True,
                "error_type": exc.__class__.__name__,
            }
            yield f"data: {json.dumps(payload, ensure_ascii=False)}\n\n"

    return StreamingResponse(event_generator(), media_type="text/event-stream")


@router.post("/conversations", summary="创建 Agent 议题")
def create_conversation(
    kb_id: Optional[int] = None,
    title: Optional[str] = None,
    conversation_type: str = "agent",
    db: Session = Depends(get_db),
    current_user_id: int = Depends(get_current_user),
):
    _require_conversation_permission(db, current_user_id, conversation_type)
    conversation = AgentService.create_conversation(
        db,
        current_user_id,
        kb_id=kb_id,
        title=title,
        conversation_type=conversation_type,
    )
    return success(data=conversation, msg="创建成功")


@router.get("/conversations", summary="Agent 议题列表")
def list_conversations(
    page: int = 1,
    page_size: int = 20,
    conversation_type: str = "agent",
    db: Session = Depends(get_db),
    current_user_id: int = Depends(get_current_user),
):
    _require_conversation_permission(db, current_user_id, conversation_type)
    result = AgentService.list_conversations(
        db,
        current_user_id,
        page,
        page_size,
        conversation_type=conversation_type,
    )
    return success(data=result, msg="获取成功")


@router.get("/conversations/{conversation_id}/messages", summary="Agent 消息列表")
def list_messages(
    conversation_id: int,
    db: Session = Depends(get_db),
    current_user_id: int = Depends(get_current_user),
):
    _require_any_conversation_permission(db, current_user_id)
    messages = AgentService.list_messages(db, conversation_id, current_user_id)
    return success(data={"messages": messages}, msg="获取成功")


@router.delete("/conversations/{conversation_id}", summary="删除 Agent 议题")
def delete_conversation(
    conversation_id: int,
    db: Session = Depends(get_db),
    current_user_id: int = Depends(get_current_user),
):
    _require_any_conversation_permission(db, current_user_id)
    AgentService.delete_conversation(db, conversation_id, current_user_id)
    return success(msg="删除成功")
