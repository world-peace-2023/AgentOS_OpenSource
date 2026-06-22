"""
检索结果重排序模块
支持 Cross-Encoder 重排序模型（本地/API两种模式）
使用场景: 向量检索 TopK 后，通过重排序提升最终结果的相关性
"""
import os
from typing import List, Dict, Optional
import numpy as np

from core.exceptions import BizException
from ai.llm_factory import LLMFactory

# 项目 models 根目录
_MODELS_ROOT = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "models",
)

# 本地候选模型路径（按优先级顺序，第一个存在的会被采用）
LOCAL_MODEL_CANDIDATES = [
    os.path.join(_MODELS_ROOT, "rerank", "BAAI", "bge-reranker-base"),
    os.path.join(_MODELS_ROOT, "rerank", "bge-reranker-base"),
    os.path.join(_MODELS_ROOT, "rerank"),
    os.path.join(_MODELS_ROOT, "BAAI", "bge-reranker-base"),
    os.path.join(_MODELS_ROOT, "bge-reranker-base"),
]

# 在线模型标识（本地不存在时自动下载）
REMOTE_MODEL_NAME = "BAAI/bge-reranker-base"

# 权重文件候选名（任一存在即可）
WEIGHT_FILE_CANDIDATES = ["pytorch_model.bin", "model.safetensors"]


def _is_valid_model_dir(path: str) -> bool:
    """判断目录是否为有效的本地模型目录（包含 config.json 与至少一个权重文件）"""
    if not os.path.isdir(path):
        return False
    if not os.path.isfile(os.path.join(path, "config.json")):
        return False
    return any(os.path.isfile(os.path.join(path, f)) for f in WEIGHT_FILE_CANDIDATES)


class Reranker:
    """
    重排序器
    支持两种模式:
    1. API模式: 调用在线重排序服务
    2. 本地模式: 使用 sentence-transformers CrossEncoder (优先加载本地，不存在则自动下载)
    """

    def __init__(
        self,
        provider: str = "heuristic",
        model_name: str = REMOTE_MODEL_NAME,
        api_key: Optional[str] = None,
        base_url: Optional[str] = None,
    ):
        self.provider = (provider or "heuristic").lower()
        self.api_key = api_key
        self.base_url = base_url
        self._local_model = None

        # 交互式 RAG 默认走轻量重排，避免每次请求加载/推理 CrossEncoder。
        # 只有显式配置 local 时，才解析并加载本地 reranker 模型。
        self._resolved_model = self._resolve_model_path(model_name) if self.provider == "local" else model_name

    def _resolve_model_path(self, model_name: str) -> str:
        """
        解析模型路径：优先使用本地路径，不存在则使用远程名称
        :param model_name: 用户传入的模型名称或路径
        :return: 本地路径（如果存在）或远程模型名
        """
        # 1. 用户显式传入的路径有效则直接采用
        if _is_valid_model_dir(model_name):
            print(f"[Reranker] 使用用户指定的本地模型路径: {model_name}")
            return model_name

        # 2. 遍历候选目录
        for candidate in LOCAL_MODEL_CANDIDATES:
            if _is_valid_model_dir(candidate):
                print(f"[Reranker] 加载本地模型成功: {candidate}")
                # 设置离线模式环境变量，避免 sentence-transformers 联网校验
                os.environ.setdefault("TRANSFORMERS_OFFLINE", "1")
                os.environ.setdefault("HF_HUB_OFFLINE", "1")
                return candidate

        # 3. 本地不存在，返回远程名称（加载时会自动下载）
        print(f"[Reranker] 本地模型未找到，将使用在线模型: {REMOTE_MODEL_NAME}（首次加载会自动下载）")
        return REMOTE_MODEL_NAME

    def _load_local_model(self):
        """懒加载本地 CrossEncoder 模型"""
        if self._local_model is None:
            try:
                from sentence_transformers import CrossEncoder
                self._local_model = CrossEncoder(self._resolved_model)
            except ImportError:
                raise BizException(
                    "本地重排序模型需要 sentence-transformers，请执行: pip install sentence-transformers"
                )
        return self._local_model

    def rerank(
        self,
        query: str,
        documents: List[Dict[str, any]],
        top_k: int = 5,
    ) -> List[Dict[str, any]]:
        """
        对检索结果进行重排序
        :param query: 查询文本
        :param documents: 检索结果列表，每项需包含 'content' 字段
        :param top_k: 返回前 top_k 个结果
        :return: 按相关性排序后的文档列表，每项增加 'rerank_score' 字段
        """
        if not documents:
            return []

        if self.provider in ("heuristic", "fast", "keyword"):
            return self._rerank_heuristic(query, documents, top_k)

        if self.provider == "local":
            try:
                return self._rerank_local(query, documents, top_k)
            except Exception as exc:
                print(f"[Reranker] 本地重排序不可用，已降级到关键词重排: {exc}", flush=True)
                return self._rerank_heuristic(query, documents, top_k)
        return self._rerank_api(query, documents, top_k)

    def _rerank_local(
        self,
        query: str,
        documents: List[Dict[str, any]],
        top_k: int,
    ) -> List[Dict[str, any]]:
        """本地模型重排序"""
        model = self._load_local_model()
        pairs = [[query, doc.get("content", "")] for doc in documents]
        scores = model.predict(pairs)

        # 将分数绑定到文档
        for i, doc in enumerate(documents):
            doc["rerank_score"] = float(scores[i])

        # 按分数降序排序
        sorted_docs = sorted(documents, key=lambda x: x["rerank_score"], reverse=True)
        return sorted_docs[:top_k]

    def _rerank_api(
        self,
        query: str,
        documents: List[Dict[str, any]],
        top_k: int,
    ) -> List[Dict[str, any]]:
        """
        API模式重排序
        如果配置了在线重排序服务则调用，否则使用简单的 BM25-like 启发式排序作为降级方案
        """
        return self._rerank_heuristic(query, documents, top_k)

    def _rerank_heuristic(
        self,
        query: str,
        documents: List[Dict[str, any]],
        top_k: int,
    ) -> List[Dict[str, any]]:
        """Lightweight fallback reranker with Chinese/English token overlap and retrieval scores."""
        query_tokens = set(self._tokenize(query))

        for doc in documents:
            content = " ".join([
                str(doc.get("content") or ""),
                str(doc.get("expanded_content") or ""),
                str(doc.get("heading_path") or ""),
                str(doc.get("file_name") or ""),
            ])
            content_tokens = set(self._tokenize(content))
            overlap = len(query_tokens & content_tokens)
            total = len(query_tokens | content_tokens)
            score = overlap / total if total > 0 else 0
            if query and query in content:
                score += 0.2
            score += float(doc.get("rrf_score") or 0) * 2.0
            score += min(float(doc.get("keyword_score") or 0), 5.0) * 0.03
            score += max(float(doc.get("vector_score") or 0), 0.0) * 0.08
            doc["rerank_score"] = score

        sorted_docs = sorted(documents, key=lambda x: x["rerank_score"], reverse=True)
        return sorted_docs[:top_k]

    @staticmethod
    def _tokenize(text: str) -> List[str]:
        import re

        text = str(text or "").lower()
        english = re.findall(r"[a-z0-9_]{2,}", text)
        chinese = re.findall(r"[\u4e00-\u9fff]{2,}", text)
        windows = []
        for item in chinese:
            for size in (2, 3, 4):
                windows.extend(item[i:i + size] for i in range(0, max(len(item) - size + 1, 0)))
        return list(dict.fromkeys(english + chinese + windows))
