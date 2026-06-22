"""
LLM 模型工厂
支持 OpenAI / Azure / Ollama / vLLM / Local 等多种模型提供商
通过统一接口封装，便于切换和扩展
"""
from typing import Optional, Dict, Any, AsyncGenerator
import httpx
from openai import AsyncOpenAI, OpenAI

from core.settings import settings
from core.exceptions import BizException


class LLMFactory:
    """LLM 模型工厂"""

    @staticmethod
    def create_client(
        provider: str = "openai",
        api_key: Optional[str] = None,
        base_url: Optional[str] = None,
        timeout: int = 60,
    ) -> OpenAI:
        """
        创建同步 LLM 客户端
        :param provider: 提供商名称
        :param api_key: API 密钥
        :param base_url: 自定义 Base URL
        :param timeout: 超时时间
        :return: OpenAI 兼容客户端
        """
        if provider in ("openai", "azure"):
            return OpenAI(
                api_key=api_key or settings.JWT_SECRET_KEY,  # fallback, 实际应从配置读取
                base_url=base_url,
                timeout=timeout,
            )
        elif provider == "qwen":
            # 通义千问兼容 OpenAI API 格式
            return OpenAI(
                api_key=api_key or settings.QWEN_API_KEY,
                base_url=base_url or settings.QWEN_BASE_URL,
                timeout=timeout,
            )
        elif provider in ("ollama", "vllm", "local"):
            # Ollama 和 vLLM 都兼容 OpenAI API 格式
            return OpenAI(
                api_key=api_key or "sk-no-key-required",
                base_url=base_url or "http://localhost:11434/v1",  # Ollama 默认
                timeout=timeout,
            )
        else:
            raise BizException(f"不支持的 LLM 提供商: {provider}")

    @staticmethod
    def create_async_client(
        provider: str = "openai",
        api_key: Optional[str] = None,
        base_url: Optional[str] = None,
        timeout: int = 60,
    ) -> AsyncOpenAI:
        """创建异步 LLM 客户端"""
        if provider in ("openai", "azure"):
            return AsyncOpenAI(
                api_key=api_key or settings.LLM_API_KEY or settings.QWEN_API_KEY,
                base_url=base_url or settings.LLM_BASE_URL or settings.QWEN_BASE_URL,
                timeout=timeout,
            )
        elif provider == "qwen":
            return AsyncOpenAI(
                api_key=api_key or settings.QWEN_API_KEY,
                base_url=base_url or settings.QWEN_BASE_URL,
                timeout=timeout,
            )
        elif provider in ("ollama", "vllm", "local"):
            return AsyncOpenAI(
                api_key=api_key or "sk-no-key-required",
                base_url=base_url or "http://localhost:11434/v1",
                timeout=timeout,
            )
        else:
            raise BizException(f"不支持的 LLM 提供商: {provider}")

    @staticmethod
    def chat(
        client: OpenAI,
        model: str,
        messages: list,
        temperature: float = 0.7,
        max_tokens: int = 4096,
        stream: bool = False,
        **kwargs
    ) -> Any:
        """
        同步聊天调用
        """
        try:
            return client.chat.completions.create(
                model=model,
                messages=messages,
                temperature=temperature,
                max_tokens=max_tokens,
                stream=stream,
                **kwargs
            )
        except Exception as e:
            raise BizException(f"LLM 调用失败: {e}")

    @staticmethod
    async def achat(
        client: AsyncOpenAI,
        model: str,
        messages: list,
        temperature: float = 0.7,
        max_tokens: int = 4096,
        stream: bool = False,
        **kwargs
    ) -> Any:
        """
        异步聊天调用
        """
        try:
            return await client.chat.completions.create(
                model=model,
                messages=messages,
                temperature=temperature,
                max_tokens=max_tokens,
                stream=stream,
                **kwargs
            )
        except Exception as e:
            raise BizException(f"LLM 调用失败: {e}")

    @staticmethod
    async def achat_stream(
        client: AsyncOpenAI,
        model: str,
        messages: list,
        temperature: float = 0.7,
        max_tokens: int = 4096,
        **kwargs
    ) -> AsyncGenerator[str, None]:
        """
        异步流式聊天调用
        逐字返回生成内容
        """
        try:
            response = await client.chat.completions.create(
                model=model,
                messages=messages,
                temperature=temperature,
                max_tokens=max_tokens,
                stream=True,
                **kwargs
            )
            async for chunk in response:
                if chunk.choices and chunk.choices[0].delta.content:
                    yield chunk.choices[0].delta.content
        except Exception as e:
            raise BizException(f"LLM 流式调用失败: {e}")


def get_default_llm_client(provider: str = "openai") -> OpenAI:
    """获取默认 LLM 客户端（便捷函数）"""
    return LLMFactory.create_client(provider=provider)


def get_default_async_llm_client(provider: str = "openai") -> AsyncOpenAI:
    """获取默认异步 LLM 客户端（便捷函数）"""
    return LLMFactory.create_async_client(provider=provider)
