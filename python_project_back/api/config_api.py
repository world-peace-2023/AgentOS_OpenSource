"""AI model configuration API."""
from typing import Optional

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from core.middleware import get_current_user
from core.response import success
from core.settings import settings
from services.config_service import ConfigService
from services.permission_service import PermissionService
from utils.db import get_db

router = APIRouter(prefix="/config", tags=["AI Config"])


@router.get("/llm", summary="Get runtime model config")
def get_llm_config(
    config_type: str = "llm",
    db: Session = Depends(get_db),
    current_user_id: int = Depends(get_current_user),
):
    PermissionService.require_menu(db, current_user_id, "config")
    config = ConfigService.get_llm_config(db, current_user_id, config_type)
    if not config:
        return success(data=None, msg="暂无配置")
    return success(data=config, msg="获取成功")


@router.post("/llm", summary="Create model config")
def save_llm_config(
    config_type: str,
    provider: str,
    model_name: str,
    api_key: Optional[str] = None,
    base_url: Optional[str] = None,
    max_tokens: int = 4096,
    temperature: float = 0.7,
    timeout: int = 60,
    extra_params: Optional[dict] = None,
    is_default: bool = False,
    db: Session = Depends(get_db),
    current_user_id: int = Depends(get_current_user),
):
    PermissionService.require_menu(db, current_user_id, "config")
    config = ConfigService.save_llm_config(
        db,
        current_user_id,
        config_type,
        provider,
        model_name,
        api_key,
        base_url,
        max_tokens,
        temperature,
        timeout,
        extra_params,
        is_default,
    )
    return success(
        data={"id": config.id, "config_type": config.config_type, "model_name": config.model_name},
        msg="保存成功",
    )


@router.get("/llm/list", summary="List model configs")
def list_llm_configs(
    config_type: Optional[str] = None,
    db: Session = Depends(get_db),
    current_user_id: int = Depends(get_current_user),
):
    PermissionService.require_menu(db, current_user_id, "config")
    configs = ConfigService.list_llm_configs(db, current_user_id, config_type)
    return success(data=configs, msg="获取成功")


@router.delete("/llm/{config_id}", summary="Delete model config")
def delete_llm_config(
    config_id: int,
    db: Session = Depends(get_db),
    current_user_id: int = Depends(get_current_user),
):
    PermissionService.require_menu(db, current_user_id, "config")
    ConfigService.delete_llm_config(db, current_user_id, config_id)
    return success(msg="删除成功")


@router.patch("/llm/{config_id}/active", summary="Enable or disable model config")
def toggle_llm_config_active(
    config_id: int,
    is_active: bool,
    db: Session = Depends(get_db),
    current_user_id: int = Depends(get_current_user),
):
    PermissionService.require_menu(db, current_user_id, "config")
    config = ConfigService.toggle_llm_config_active(db, current_user_id, config_id, is_active)
    return success(
        data={
            "id": config.id,
            "config_type": config.config_type,
            "is_active": config.is_active,
        },
        msg="更新成功",
    )


@router.patch("/llm/{config_id}/default", summary="Set default model config")
def set_llm_config_default(
    config_id: int,
    db: Session = Depends(get_db),
    current_user_id: int = Depends(get_current_user),
):
    PermissionService.require_menu(db, current_user_id, "config")
    config = ConfigService.set_llm_config_default(db, current_user_id, config_id)
    return success(
        data={
            "id": config.id,
            "config_type": config.config_type,
            "is_default": config.is_default,
            "is_active": config.is_active,
        },
        msg="已设为默认配置",
    )


@router.get("/check", summary="Check model config status")
def check_config_status(
    db: Session = Depends(get_db),
    current_user_id: int = Depends(get_current_user),
):
    if not (
        PermissionService.can_access_menu(db, current_user_id, "config")
        or PermissionService.can_access_menu(db, current_user_id, "chat")
        or PermissionService.can_access_menu(db, current_user_id, "agent")
        or PermissionService.can_access_menu(db, current_user_id, "text2sql")
    ):
        PermissionService.require_menu(db, current_user_id, "config")
    llm_config = ConfigService.get_llm_config(db, current_user_id, "llm")
    embedding_config = ConfigService.get_llm_config(db, current_user_id, "embedding")
    reranker_config = ConfigService.get_llm_config(db, current_user_id, "reranker")

    llm_ready = llm_config is not None or (settings.LLM_API_KEY and settings.LLM_PROVIDER)
    embedding_ready = embedding_config is not None or (
        settings.EMBEDDING_API_KEY and settings.EMBEDDING_PROVIDER
    )
    reranker_ready = reranker_config is not None

    return success(
        data={
            "llm": {
                "configured": llm_ready,
                "provider": llm_config.get("provider") if llm_config else settings.LLM_PROVIDER,
                "model_name": llm_config.get("model_name") if llm_config else settings.LLM_MODEL,
            },
            "embedding": {
                "configured": embedding_ready,
                "provider": embedding_config.get("provider")
                if embedding_config
                else settings.EMBEDDING_PROVIDER,
                "model_name": embedding_config.get("model_name")
                if embedding_config
                else settings.EMBEDDING_MODEL,
            },
            "reranker": {
                "configured": reranker_ready,
                "provider": reranker_config.get("provider") if reranker_config else None,
                "model_name": reranker_config.get("model_name") if reranker_config else None,
            },
        },
        msg="获取成功",
    )
