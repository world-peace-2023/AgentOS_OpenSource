"""
中间件：JWT 鉴权 + 请求日志 + CORS
"""
import time
import logging
from typing import Optional

from fastapi import Request, Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.orm import Session

from core.security import decode_access_token
from core.exceptions import AuthException
from utils.db import get_db
from db_models.db_models import User

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger("api")

# Token 校验方案
security = HTTPBearer(auto_error=False)


async def get_current_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security),
) -> int:
    """
    JWT 鉴权依赖：从请求头中提取并校验 Token，返回用户 ID
    用法：在需要鉴权的接口中注入 Depends(get_current_user)
    """
    if not credentials:
        raise AuthException("缺少 Authorization 请求头")

    token = credentials.credentials
    if not token:
        raise AuthException("Token 不能为空")

    payload = decode_access_token(token)
    user_id = payload.get("sub")
    if not user_id:
        raise AuthException("Token 格式错误")

    return int(user_id)


async def request_logger_middleware(request: Request, call_next):
    """
    请求日志中间件：记录每个请求的耗时、状态码、方法、路径
    注意：SSE/流式接口不读取 body，避免与 StreamingResponse 冲突
    """
    start_time = time.time()
    client_host = request.client.host if request.client else "unknown"

    # 跳过 SSE/流式接口的 body 读取
    # 检查 Accept 头和请求路径（流式接口路径）
    stream_paths = ["/rag/chat/stream", "/agent/chat/stream", "/text2sql/query/stream"]
    is_streaming_path = any(request.url.path.startswith(p) for p in stream_paths)
    is_streaming_header = "text/event-stream" in request.headers.get("accept", "")
    is_streaming = is_streaming_path or is_streaming_header
    is_upload = "multipart/form-data" in request.headers.get("content-type", "")

    body = ""
    if request.method in ("POST", "PUT", "PATCH") and not is_streaming and not is_upload:
        try:
            body_bytes = await request.body()
            body = body_bytes.decode("utf-8", errors="ignore")[:500]
            # 重新注入 body，供下游路由使用
            body_sent = False
            original_receive = request.receive

            async def receive():
                nonlocal body_sent
                if not body_sent:
                    body_sent = True
                    return {"type": "http.request", "body": body_bytes}
                return {"type": "http.disconnect"}

            request._receive = receive
        except Exception:
            pass

    response = await call_next(request)

    duration = time.time() - start_time
    logger.info(
        f"{request.method} {request.url.path} | "
        f"status={response.status_code} | "
        f"time={duration*1000:.1f}ms | "
        f"client={client_host}"
    )

    return response


async def add_security_headers_middleware(request: Request, call_next):
    """
    安全响应头中间件
    """
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["X-XSS-Protection"] = "1; mode=block"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    return response
