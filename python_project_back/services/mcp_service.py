"""
MCP (Model Context Protocol) 服务
支持集成外部 MCP 服务器（工具调用）和提供本系统的 MCP Server
"""
import json
from typing import List, Optional, Dict, Any
from sqlalchemy.orm import Session

from core.exceptions import BizException, NotFoundException
from db_models.db_models import MCPServer


class MCPService:
    """MCP 服务"""

    @staticmethod
    def create_server(
        db: Session,
        user_id: int,
        name: str,
        server_type: str,
        endpoint: str,
        transport_config: Optional[dict] = None,
        tools_enabled: Optional[list] = None,
    ) -> MCPServer:
        """创建 MCP 服务器配置"""
        server = MCPServer(
            user_id=user_id,
            name=name,
            server_type=server_type,
            endpoint=endpoint,
            transport_config=transport_config,
            tools_enabled=tools_enabled,
            is_active=True,
        )
        db.add(server)
        db.commit()
        db.refresh(server)
        return server

    @staticmethod
    def list_servers(db: Session, user_id: int) -> List[MCPServer]:
        """列出用户的 MCP 服务器"""
        return db.query(MCPServer).filter(
            MCPServer.user_id == user_id,
            MCPServer.is_active == True,
        ).order_by(MCPServer.created_at.desc()).all()

    @staticmethod
    def get_server(db: Session, server_id: int, user_id: int) -> MCPServer:
        """获取 MCP 服务器配置"""
        server = db.query(MCPServer).filter(
            MCPServer.id == server_id,
            MCPServer.user_id == user_id,
        ).first()
        if not server:
            raise NotFoundException("MCP 服务器不存在")
        return server

    @staticmethod
    def delete_server(db: Session, server_id: int, user_id: int) -> None:
        """删除 MCP 服务器配置"""
        server = MCPService.get_server(db, server_id, user_id)
        server.is_active = False
        db.commit()

    @staticmethod
    def test_connection(server: MCPServer) -> dict:
        """
        测试 MCP 服务器连接
        返回连接状态和可用工具列表
        """
        try:
            if server.server_type == "sse":
                import httpx
                with httpx.Client(timeout=10) as client:
                    # MCP SSE 协议：先发送初始化请求
                    response = client.post(
                        server.endpoint,
                        json={"jsonrpc": "2.0", "method": "initialize", "id": 1},
                    )
                    if response.status_code == 200:
                        return {"status": "ok", "message": "SSE 连接成功", "tools": []}
                    else:
                        return {"status": "error", "message": f"HTTP {response.status_code}"}
            else:
                return {"status": "ok", "message": "STDIO 类型请手动测试", "tools": []}
        except Exception as e:
            return {"status": "error", "message": str(e)}

    @staticmethod
    def chat_with_mcp(
        db: Session,
        user_id: int,
        server_id: int,
        message: str,
        llm_config: Optional[dict] = None,
    ) -> dict:
        """
        通过 MCP 服务器进行对话
        简化版：调用 MCP 工具，然后将结果交给 LLM 生成回复
        """
        server = MCPService.get_server(db, server_id, user_id)

        # TODO: 实现完整的 MCP 客户端协议
        # 1. 连接 MCP 服务器
        # 2. 获取可用工具列表
        # 3. LLM 决策调用哪些工具
        # 4. 执行工具调用
        # 5. 将结果返回给 LLM 生成最终回复

        return {
            "answer": f"MCP 对话功能开发中。服务器: {server.name}, 消息: {message}",
            "tools_used": [],
        }

    # ==================== 本系统 MCP Server 接口 ====================

    @staticmethod
    def get_system_tools() -> List[dict]:
        """
        获取本系统作为 MCP Server 时暴露的工具列表
        """
        return [
            {
                "name": "knowledge_base_search",
                "description": "在知识库中搜索相关内容",
                "parameters": {
                    "query": {"type": "string", "description": "搜索关键词"},
                    "kb_id": {"type": "integer", "description": "知识库ID"},
                },
            },
            {
                "name": "text2sql_query",
                "description": "通过自然语言查询数据库",
                "parameters": {
                    "data_source_id": {"type": "integer", "description": "数据源ID"},
                    "question": {"type": "string", "description": "自然语言问题"},
                },
            },
            {
                "name": "file_upload_status",
                "description": "查询文件上传任务状态",
                "parameters": {
                    "task_id": {"type": "integer", "description": "任务ID"},
                },
            },
        ]
