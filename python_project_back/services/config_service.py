"""User model configuration service."""
from typing import Optional

from sqlalchemy.orm import Session

from core.exceptions import BizException
from db_models.db_models import LLMConfig
from utils.redis_util import redis_client


class ConfigService:
    """Manage LLM / embedding / reranker configs with Redis cache."""

    CACHE_EXPIRE = 3600

    @staticmethod
    def _clear_runtime_cache(user_id: int, config_type: str) -> None:
        try:
            redis_client.delete_user_config(user_id, config_type)
        except Exception:
            pass

    @staticmethod
    def _ensure_one_active(db: Session, user_id: int, config_type: str) -> Optional[LLMConfig]:
        """Keep exactly one active config for each model type.

        Old data may contain multiple active rows. Normalize it every time the
        runtime config or config list is read so the UI and runtime cannot drift.
        """
        active_configs = db.query(LLMConfig).filter(
            LLMConfig.user_id == user_id,
            LLMConfig.config_type == config_type,
            LLMConfig.is_active == True,
            LLMConfig.is_deleted == False,
        ).order_by(LLMConfig.is_default.desc(), LLMConfig.created_at.desc()).all()
        if active_configs:
            active = active_configs[0]
            changed = False
            for duplicate in active_configs[1:]:
                duplicate.is_active = False
                changed = True
            if changed:
                db.commit()
                db.refresh(active)
            return active

        fallback = db.query(LLMConfig).filter(
            LLMConfig.user_id == user_id,
            LLMConfig.config_type == config_type,
            LLMConfig.is_deleted == False,
        ).order_by(LLMConfig.is_default.desc(), LLMConfig.created_at.desc()).first()
        if fallback:
            fallback.is_active = True
            db.commit()
            db.refresh(fallback)
        return fallback

    @staticmethod
    def _to_runtime_dict(config: LLMConfig) -> dict:
        return {
            "id": config.id,
            "config_type": config.config_type,
            "provider": config.provider,
            "model_name": config.model_name,
            "api_key": config.api_key,
            "base_url": config.base_url,
            "max_tokens": config.max_tokens,
            "temperature": config.temperature,
            "timeout": config.timeout,
            "extra_params": config.extra_params,
            "is_default": config.is_default,
            "is_active": config.is_active,
        }

    @staticmethod
    def get_llm_config(db: Session, user_id: int, config_type: str = "llm") -> Optional[dict]:
        """Get the active config used at runtime."""
        try:
            cached = redis_client.get_user_config(user_id, config_type)
        except Exception:
            cached = None
        if cached:
            return cached

        config = db.query(LLMConfig).filter(
            LLMConfig.user_id == user_id,
            LLMConfig.config_type == config_type,
            LLMConfig.is_active == True,
            LLMConfig.is_deleted == False,
        ).order_by(LLMConfig.is_default.desc(), LLMConfig.created_at.desc()).first()

        if not config:
            config = ConfigService._ensure_one_active(db, user_id, config_type)
            if not config:
                return None

        result = ConfigService._to_runtime_dict(config)
        try:
            redis_client.set_user_config(user_id, config_type, result, ConfigService.CACHE_EXPIRE)
        except Exception:
            pass
        return result

    @staticmethod
    def save_llm_config(
        db: Session,
        user_id: int,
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
    ) -> LLMConfig:
        """Create a model config and refresh the runtime cache."""
        if is_default:
            db.query(LLMConfig).filter(
                LLMConfig.user_id == user_id,
                LLMConfig.config_type == config_type,
                LLMConfig.is_deleted == False,
            ).update({"is_default": False})
        db.query(LLMConfig).filter(
            LLMConfig.user_id == user_id,
            LLMConfig.config_type == config_type,
            LLMConfig.is_deleted == False,
        ).update({"is_active": False})

        config = LLMConfig(
            user_id=user_id,
            config_type=config_type,
            provider=provider,
            model_name=model_name,
            api_key=api_key,
            base_url=base_url,
            max_tokens=max_tokens,
            temperature=temperature,
            timeout=timeout,
            extra_params=extra_params,
            is_default=is_default,
            is_active=True,
        )
        db.add(config)
        db.commit()
        db.refresh(config)

        ConfigService._clear_runtime_cache(user_id, config_type)
        return config

    @staticmethod
    def delete_llm_config(db: Session, user_id: int, config_id: int) -> None:
        """Delete a config, while keeping at least one config per model type."""
        config = db.query(LLMConfig).filter(
            LLMConfig.id == config_id,
            LLMConfig.user_id == user_id,
            LLMConfig.is_deleted == False,
        ).first()
        if not config:
            raise BizException("配置不存在")

        total_count = db.query(LLMConfig).filter(
            LLMConfig.user_id == user_id,
            LLMConfig.config_type == config.config_type,
            LLMConfig.is_deleted == False,
        ).count()
        if total_count <= 1:
            raise BizException("至少保留一个模型配置，不能删除最后一个配置")
        if config.is_default:
            raise BizException("当前使用中的配置不能删除")

        config_type = config.config_type
        config.is_deleted = True
        config.is_active = False
        db.commit()
        ConfigService._ensure_one_active(db, user_id, config_type)
        ConfigService._clear_runtime_cache(user_id, config_type)

    @staticmethod
    def toggle_llm_config_active(db: Session, user_id: int, config_id: int, is_active: bool) -> LLMConfig:
        """Enable or disable a model config without deleting it."""
        config = db.query(LLMConfig).filter(
            LLMConfig.id == config_id,
            LLMConfig.user_id == user_id,
            LLMConfig.is_deleted == False,
        ).first()
        if not config:
            raise BizException("配置不存在")

        config_type = config.config_type
        if is_active:
            db.query(LLMConfig).filter(
                LLMConfig.user_id == user_id,
                LLMConfig.config_type == config_type,
                LLMConfig.is_deleted == False,
                LLMConfig.id != config.id,
            ).update({"is_active": False})
            config.is_active = True
        else:
            config.is_active = False
        db.commit()

        active_config = ConfigService._ensure_one_active(db, user_id, config_type)
        if active_config and active_config.id != config.id:
            config = active_config
        else:
            db.refresh(config)
        ConfigService._clear_runtime_cache(user_id, config_type)
        return config

    @staticmethod
    def set_llm_config_default(db: Session, user_id: int, config_id: int) -> LLMConfig:
        """Set an existing model config as the runtime default."""
        config = db.query(LLMConfig).filter(
            LLMConfig.id == config_id,
            LLMConfig.user_id == user_id,
            LLMConfig.is_deleted == False,
        ).first()
        if not config:
            raise BizException("配置不存在")

        db.query(LLMConfig).filter(
            LLMConfig.user_id == user_id,
            LLMConfig.config_type == config.config_type,
            LLMConfig.is_deleted == False,
        ).update({"is_default": False, "is_active": False})

        config.is_default = True
        config.is_active = True
        db.commit()
        db.refresh(config)
        ConfigService._clear_runtime_cache(user_id, config.config_type)
        return config

    @staticmethod
    def list_llm_configs(db: Session, user_id: int, config_type: Optional[str] = None) -> list:
        """List all configs, including disabled ones."""
        if config_type:
            ConfigService._ensure_one_active(db, user_id, config_type)
        else:
            existing_types = [
                row[0]
                for row in db.query(LLMConfig.config_type).filter(
                    LLMConfig.user_id == user_id,
                    LLMConfig.is_deleted == False,
                ).distinct().all()
            ]
            for existing_type in existing_types:
                ConfigService._ensure_one_active(db, user_id, existing_type)

        query = db.query(LLMConfig).filter(
            LLMConfig.user_id == user_id,
            LLMConfig.is_deleted == False,
        )
        if config_type:
            query = query.filter(LLMConfig.config_type == config_type)

        configs = query.order_by(
            LLMConfig.is_active.desc(),
            LLMConfig.is_default.desc(),
            LLMConfig.created_at.desc(),
        ).all()
        return [
            {
                "id": c.id,
                "config_type": c.config_type,
                "provider": c.provider,
                "model_name": c.model_name,
                "base_url": c.base_url,
                "max_tokens": c.max_tokens,
                "temperature": c.temperature,
                "is_default": c.is_default,
                "is_active": c.is_active,
            }
            for c in configs
        ]

    @staticmethod
    def get_cached_data(key: str):
        return redis_client.get_json(key)

    @staticmethod
    def set_cached_data(key: str, data, expire: int = 3600) -> bool:
        return redis_client.set_json(key, data, expire)

    @staticmethod
    def delete_cached_data(key: str) -> int:
        return redis_client.delete(key)
