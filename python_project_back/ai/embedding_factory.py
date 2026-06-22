"""
Embedding 模型工厂
支持 OpenAI / Ollama / vLLM / Local 等多种 Embedding 提供商
"""
from typing import Callable, Optional, List
import numpy as np
from openai import OpenAI

from core.exceptions import BizException
from ai.llm_factory import LLMFactory


class EmbeddingFactory:
    """Embedding 模型工厂"""

    @staticmethod
    def create_client(
        provider: str = "openai",
        api_key: Optional[str] = None,
        base_url: Optional[str] = None,
    ) -> OpenAI:
        """
        创建 Embedding 客户端
        Ollama 和 vLLM 也兼容 OpenAI 的 Embedding 接口
        """
        return LLMFactory.create_client(
            provider=provider,
            api_key=api_key,
            base_url=base_url,
        )

    @staticmethod
    def embed_texts(
        client: OpenAI,
        model: str,
        texts: List[str],
        batch_size: int = 25,
        progress_callback: Optional[Callable[[int, int], None]] = None,
    ) -> List[List[float]]:
        """
        批量文本向量化
        :param client: OpenAI 兼容客户端
        :param model: 模型名称
        :param texts: 文本列表
        :param batch_size: 每批处理数量
        :return: 向量列表
        """
        if not texts:
            return []

        safe_batch_size = max(1, min(batch_size, 25))
        all_embeddings = []
        try:
            for i in range(0, len(texts), safe_batch_size):
                batch = texts[i:i + safe_batch_size]
                response = client.embeddings.create(
                    model=model,
                    input=batch,
                )
                batch_embeddings = [item.embedding for item in response.data]
                all_embeddings.extend(batch_embeddings)
                if progress_callback:
                    progress_callback(min(i + len(batch), len(texts)), len(texts))
            return all_embeddings
        except Exception as e:
            raise BizException(f"Embedding 向量化失败: {e}")

    @staticmethod
    def embed_query(
        client: OpenAI,
        model: str,
        text: str,
    ) -> List[float]:
        """
        单条查询向量化
        """
        try:
            response = client.embeddings.create(
                model=model,
                input=[text],
            )
            return response.data[0].embedding
        except Exception as e:
            raise BizException(f"查询向量化失败: {e}")


def cosine_similarity(vec1: List[float], vec2: List[float]) -> float:
    """计算余弦相似度"""
    a = np.array(vec1)
    b = np.array(vec2)
    return float(np.dot(a, b) / (np.linalg.norm(a) * np.linalg.norm(b)))
