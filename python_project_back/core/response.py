"""
统一 API 响应格式
提供全局异常处理器 + 快捷响应函数
"""
import logging
from typing import Any, Optional
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError
from starlette.exceptions import HTTPException as StarletteHTTPException

from core.exceptions import BizException

logger = logging.getLogger("api.exception")


def init_response(app: FastAPI) -> None:
    """
    为 FastAPI 应用注册全局异常处理器
    """

    @app.exception_handler(StarletteHTTPException)
    async def http_exception_handler(request: Request, exc: StarletteHTTPException) -> JSONResponse:
        """捕获 FastAPI / Starlette 原生 HTTPException"""
        return JSONResponse(
            status_code=exc.status_code,
            content={
                "code": exc.status_code,
                "msg": exc.detail,
                "data": None,
            },
        )

    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(request: Request, exc: RequestValidationError) -> JSONResponse:
        """捕获请求参数校验异常（422）"""
        errors = exc.errors()
        # 提取第一个错误信息作为提示
        first_error = errors[0] if errors else {}
        msg = f"{first_error.get('loc', ['参数'])[-1]}: {first_error.get('msg', '校验失败')}"
        return JSONResponse(
            status_code=422,
            content={
                "code": 422,
                "msg": msg,
                "data": None,
            },
        )

    @app.exception_handler(BizException)
    async def biz_exception_handler(request: Request, exc: BizException) -> JSONResponse:
        """捕获自定义业务异常"""
        return JSONResponse(
            status_code=exc.code,
            content={
                "code": exc.code,
                "msg": exc.message,
                "data": None,
            },
        )

    @app.exception_handler(Exception)
    async def global_exception_handler(request: Request, exc: Exception) -> JSONResponse:
        """兜底：捕获所有未被处理的异常（500）"""
        logger.exception("Unhandled exception: %s %s", request.method, request.url.path)
        detail = "服务暂时不可用，请稍后重试"

        return JSONResponse(
            status_code=500,
            content={
                "code": 500,
                "msg": detail,
                "data": None,
            },
        )


def success(data: Optional[Any] = None, msg: str = "操作成功") -> dict:
    """成功响应快捷函数"""
    return {"code": 200, "msg": msg, "data": data}


def fail(msg: str = "操作失败", code: int = 400, data: Optional[Any] = None) -> dict:
    """失败响应快捷函数"""
    return {"code": code, "msg": msg, "data": data}
