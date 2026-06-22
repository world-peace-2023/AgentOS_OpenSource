"""
AI智能综合系统 - FastAPI 入口
运行：python main.py
"""
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from core.settings import settings
from core.response import init_response
from core.middleware import request_logger_middleware, add_security_headers_middleware
from core.exceptions import BizException

# API 路由
from api.user_api import router as user_router
from api.file_api import router as file_router
from api.kb_api import router as kb_router
from api.config_api import router as config_router
from api.rag_api import router as rag_router
from api.text2sql_api import router as text2sql_router
from api.mcp_api import router as mcp_router
from api.dashboard_api import router as dashboard_router
from api.agent_api import router as agent_router
from api.task_api import router as task_router
from api.feedback_api import router as feedback_router
from api.permission_api import router as permission_router
from api.wiki_api import router as wiki_router

# 配置日志
logging.basicConfig(
    level=logging.INFO if not settings.DEBUG else logging.DEBUG,
    format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger("main")


@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    应用生命周期管理
    - startup: 服务启动时执行
    - shutdown: 服务关闭时执行
    """
    logger.info("=" * 50)
    logger.info(f"【{settings.PROJECT_NAME}】服务启动中...")
    logger.info(f"环境: {settings.ENV}")
    logger.info(f"DEBUG: {settings.DEBUG}")
    logger.info(f"数据库: {settings.DB_HOST}:{settings.DB_PORT}/{settings.DB_NAME}")
    logger.info(f"JWT 过期时间: {settings.ACCESS_TOKEN_EXPIRE_MINUTES} 分钟")
    logger.info("=" * 50)
    yield
    logger.info("服务已关闭")


# 创建 FastAPI 应用
app = FastAPI(
    title=settings.PROJECT_NAME,
    version="1.0.0",
    description="AI 智能综合系统后端 API - 集知识库、文件管理、智能对话于一体",
    docs_url="/docs" if settings.DEBUG else None,
    redoc_url="/redoc" if settings.DEBUG else None,
    openapi_url="/openapi.json" if settings.DEBUG else None,
    lifespan=lifespan,
)

# ========== 中间件注册 ==========

# 1. CORS 跨域（开发环境放宽限制）
cors_origins = (
    ["*"]
    if settings.ENV == "dev"
    else [
        "http://localhost:5173",
        "http://localhost:4173",
        "http://127.0.0.1:5173",
    ]
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 2. 请求日志中间件
@app.middleware("http")
async def log_middleware(request, call_next):
    return await request_logger_middleware(request, call_next)

# 3. 安全响应头中间件
@app.middleware("http")
async def security_headers_middleware(request, call_next):
    return await add_security_headers_middleware(request, call_next)

# ========== 全局异常处理器 ==========
init_response(app)

# ========== API 路由注册 ==========
# Vite 代理 rewrite: /api/xxx -> /xxx，所以后端不需要 /api 前缀
# 登录:     POST /login
# 注册:     POST /register
# 用户:     GET  /user/info
# 文件:     POST /file/upload
# 知识库:   POST /kb
# 配置:     GET  /config/llm
# RAG:      POST /rag/chat
# text2SQL: POST /text2sql/query
# MCP:      POST /mcp/server
# Agent:    POST /agent/chat
# Tasks:    GET  /tasks

app.include_router(user_router)
app.include_router(file_router)
app.include_router(kb_router)
app.include_router(config_router)
app.include_router(rag_router)
app.include_router(text2sql_router)
app.include_router(mcp_router)
app.include_router(dashboard_router)
app.include_router(agent_router)
app.include_router(task_router)
app.include_router(feedback_router)
app.include_router(permission_router)
app.include_router(wiki_router)


# ========== 健康检查 ==========
@app.get("/health", summary="服务健康检查")
def health():
    """用于负载均衡和监控探活"""
    return {"status": "ok", "service": settings.PROJECT_NAME}


@app.get("/", summary="根路径")
def root():
    return {
        "code": 200,
        "msg": f"{settings.PROJECT_NAME} 服务已启动",
        "data": {"version": "1.0.0", "docs": "/docs"},
    }


# ========== 启动入口 ==========
if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=8000,
        reload=settings.DEBUG,
        log_level="info",
    )
