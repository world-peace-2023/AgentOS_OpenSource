"""
Redis 工具类
支持字符串、哈希、列表、集合等操作，用于用户配置缓存和会话状态
"""
import json
import pickle
from typing import Any, Optional, Union

import redis

from core.settings import settings


class RedisClient:
    """Redis 客户端"""

    _instance = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
            cls._instance._init_client()
        return cls._instance

    def _init_client(self):
        self._memory = {}
        try:
            self.client = redis.Redis(
                host=settings.REDIS_HOST,
                port=settings.REDIS_PORT,
                password=settings.REDIS_PASSWORD or None,
                db=settings.REDIS_DB,
                decode_responses=True,
                socket_connect_timeout=5,
                socket_timeout=5,
            )
            self.client.ping()
        except redis.ConnectionError:
            # Redis 未启动时降级：使用内存字典模拟
            self.client = None

    def _fallback(self):
        self.client = None

    def _key(self, key: str) -> str:
        """添加项目前缀，避免键冲突"""
        return f"ai_sys:{key}"

    # ==================== String 操作 ====================

    def get(self, key: str) -> Optional[str]:
        """获取字符串值"""
        if self.client is None:
            return self._memory.get(self._key(key))
        try:
            return self.client.get(self._key(key))
        except redis.RedisError:
            self._fallback()
            return self._memory.get(self._key(key))

    def set(self, key: str, value: Union[str, int, float], expire: Optional[int] = None) -> bool:
        """设置字符串值，expire 单位为秒"""
        k = self._key(key)
        if self.client is None:
            self._memory[k] = str(value)
            return True
        try:
            return self.client.set(k, value, ex=expire)
        except redis.RedisError:
            self._fallback()
            self._memory[k] = str(value)
            return True

    def delete(self, key: str) -> int:
        """删除键"""
        k = self._key(key)
        if self.client is None:
            return 1 if self._memory.pop(k, None) is not None else 0
        try:
            return self.client.delete(k)
        except redis.RedisError:
            self._fallback()
            return 1 if self._memory.pop(k, None) is not None else 0

    def exists(self, key: str) -> bool:
        """判断键是否存在"""
        k = self._key(key)
        if self.client is None:
            return k in self._memory
        try:
            return self.client.exists(k) > 0
        except redis.RedisError:
            self._fallback()
            return k in self._memory

    def expire(self, key: str, seconds: int) -> bool:
        """设置过期时间"""
        if self.client is None:
            return True
        try:
            return self.client.expire(self._key(key), seconds)
        except redis.RedisError:
            self._fallback()
            return True

    # ==================== Hash 操作 ====================

    def hget(self, key: str, field: str) -> Optional[str]:
        """获取哈希字段值"""
        if self.client is None:
            return self._memory.get(self._key(key), {}).get(field)
        try:
            return self.client.hget(self._key(key), field)
        except redis.RedisError:
            self._fallback()
            return self._memory.get(self._key(key), {}).get(field)

    def hgetall(self, key: str) -> dict:
        """获取哈希所有字段"""
        if self.client is None:
            return self._memory.get(self._key(key), {})
        try:
            result = self.client.hgetall(self._key(key))
            return result or {}
        except redis.RedisError:
            self._fallback()
            return self._memory.get(self._key(key), {})

    def hset(self, key: str, field: str, value: str) -> int:
        """设置哈希字段值"""
        k = self._key(key)
        if self.client is None:
            if k not in self._memory:
                self._memory[k] = {}
            self._memory[k][field] = str(value)
            return 1
        try:
            return self.client.hset(k, field, value)
        except redis.RedisError:
            self._fallback()
            if k not in self._memory:
                self._memory[k] = {}
            self._memory[k][field] = str(value)
            return 1

    def hmset(self, key: str, mapping: dict, expire: Optional[int] = None) -> bool:
        """批量设置哈希字段"""
        k = self._key(key)
        if self.client is None:
            self._memory[k] = {str(fk): str(fv) for fk, fv in mapping.items()}
            return True
        try:
            result = self.client.hset(k, mapping=mapping)
            if expire:
                self.client.expire(k, expire)
            return result is not None
        except redis.RedisError:
            self._fallback()
            self._memory[k] = {str(fk): str(fv) for fk, fv in mapping.items()}
            return True

    def hdel(self, key: str, *fields: str) -> int:
        """删除哈希字段"""
        if self.client is None:
            d = self._memory.get(self._key(key), {})
            count = 0
            for f in fields:
                if f in d:
                    del d[f]
                    count += 1
            return count
        try:
            return self.client.hdel(self._key(key), *fields)
        except redis.RedisError:
            self._fallback()
            d = self._memory.get(self._key(key), {})
            count = 0
            for f in fields:
                if f in d:
                    del d[f]
                    count += 1
            return count

    # ==================== JSON 操作 ====================

    def get_json(self, key: str) -> Optional[Any]:
        """获取 JSON 对象"""
        value = self.get(key)
        if value is None:
            return None
        try:
            return json.loads(value)
        except json.JSONDecodeError:
            return value

    def set_json(self, key: str, value: Any, expire: Optional[int] = None) -> bool:
        """存储 JSON 对象"""
        return self.set(key, json.dumps(value, ensure_ascii=False, default=str), expire)

    # ==================== 用户配置专用 ====================

    def get_user_config(self, user_id: int, config_type: str = "llm") -> Optional[dict]:
        """获取用户配置（优先从 Redis 读取）"""
        return self.get_json(f"user:{user_id}:config:{config_type}")

    def set_user_config(self, user_id: int, config_type: str, config: dict, expire: int = 3600) -> bool:
        """设置用户配置（写入 Redis）"""
        return self.set_json(f"user:{user_id}:config:{config_type}", config, expire)

    def delete_user_config(self, user_id: int, config_type: str = "llm") -> int:
        """删除用户配置缓存"""
        return self.delete(f"user:{user_id}:config:{config_type}")

    def get_conversation_context(self, conversation_id: int) -> Optional[dict]:
        """获取对话上下文（用于多轮对话）"""
        return self.get_json(f"conversation:{conversation_id}:context")

    def set_conversation_context(self, conversation_id: int, context: dict, expire: int = 86400) -> bool:
        """存储对话上下文"""
        return self.set_json(f"conversation:{conversation_id}:context", context, expire)


# 全局 Redis 客户端实例
redis_client = RedisClient()
