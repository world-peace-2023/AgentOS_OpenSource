"""
MCP API
支持 MCP 服务器管理和 MCP 对话
"""
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from typing import Optional, List

from utils.db import get_db
from core.middleware import get_current_user
from core.response import success, fail
from services.mcp_service import MCPService

router = APIRouter(prefix="/mcp", tags=["MCP"])


@router.post("/server", summary="添加MCP服务器")
def create_mcp_server(
    name: str,
    server_type: str,
    endpoint: str,
    transport_config: Optional[dict] = None,
    tools_enabled: Optional[List[str]] = None,
    db: Session = Depends(get_db),
    current_user_id: int = Depends(get_current_user),
):
    """
    添加 MCP 服务器配置
    - server_type: sse / stdio
    - endpoint: SSE URL 或命令路径
    """
    server = MCPService.create_server(
        db, current_user_id, name, server_type, endpoint,
        transport_config, tools_enabled,
    )
    return success(
        data={"id": server.id, "name": server.name, "type": server.server_type},
        msg="添加成功",
    )


@router.get("/server", summary="MCP服务器列表")
def list_mcp_servers(
    db: Session = Depends(get_db),
    current_user_id: int = Depends(get_current_user),
):
    """获取当前用户的 MCP 服务器列表"""
    servers = MCPService.list_servers(db, current_user_id)
    return success(
        data=[
            {
                "id": s.id,
                "name": s.name,
                "server_type": s.server_type,
                "endpoint": s.endpoint,
                "is_active": s.is_active,
            }
            for s in servers
        ],
        msg="获取成功",
    )


@router.delete("/server/{server_id}", summary="删除MCP服务器")
def delete_mcp_server(
    server_id: int,
    db: Session = Depends(get_db),
    current_user_id: int = Depends(get_current_user),
):
    """删除 MCP 服务器配置"""
    MCPService.delete_server(db, server_id, current_user_id)
    return success(msg="删除成功")


@router.post("/server/{server_id}/test", summary="测试MCP连接")
def test_mcp_connection(
    server_id: int,
    db: Session = Depends(get_db),
    current_user_id: int = Depends(get_current_user),
):
    """测试 MCP 服务器连接"""
    server = MCPService.get_server(db, server_id, current_user_id)
    result = MCPService.test_connection(server)
    return success(data=result, msg="测试完成")


@router.post("/chat", summary="MCP对话")
def mcp_chat(
    server_id: int,
    message: str,
    db: Session = Depends(get_db),
    current_user_id: int = Depends(get_current_user),
):
    """
    通过 MCP 服务器进行对话
    - 调用 MCP 工具
    - LLM 生成回复
    """
    result = MCPService.chat_with_mcp(db, current_user_id, server_id, message)
    return success(data=result, msg="对话完成")


@router.get("/tools", summary="获取系统工具列表")
def get_system_tools():
    """
    获取本系统作为 MCP Server 时暴露的工具列表
    """
    tools = MCPService.get_system_tools()
    return success(data={"tools": tools}, msg="获取成功")
