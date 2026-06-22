"""
RAG retrieval pipeline.

Flow:
query -> semantic retrieval + keyword retrieval -> RRF fusion -> rerank
-> small-to-big expansion -> prompt -> LLM answer.
"""
from __future__ import annotations

import re
import time
from collections import Counter
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
from sqlalchemy import or_
from sqlalchemy.orm import Session

from ai.embedding_factory import EmbeddingFactory
from ai.llm_factory import LLMFactory
from ai.reranker import Reranker
from db_models.db_models import DocumentChunk, File


class RAGPipeline:
    """RAG retrieval and answer generation pipeline."""

    RRF_K = 60
    SOURCE_WEIGHTS = {
        "semantic": 1.15,
        "keyword": 1.0,
    }
    MAX_QUERY_VARIANTS = 2
    MAX_KEYWORD_TOKENS = 10
    DEFAULT_RETRIEVE_TOP_K = 6
    DEFAULT_RERANK_TOP_K = 3
    CONTEXT_CHAR_LIMIT = 900
    RERANKER_PROVIDER = "heuristic"

    def __init__(
        self,
        llm_provider: str = "openai",
        llm_model: str = "gpt-4o",
        embedding_provider: str = "openai",
        embedding_model: str = "text-embedding-3-large",
        reranker_model: str = "BAAI/bge-reranker-base",
        llm_api_key: Optional[str] = None,
        llm_base_url: Optional[str] = None,
        embedding_api_key: Optional[str] = None,
        embedding_base_url: Optional[str] = None,
    ):
        self.llm_client = LLMFactory.create_client(
            provider=llm_provider,
            api_key=llm_api_key,
            base_url=llm_base_url,
        )
        self.llm_model = llm_model

        self.embedding_client = EmbeddingFactory.create_client(
            provider=embedding_provider,
            api_key=embedding_api_key,
            base_url=embedding_base_url,
        )
        self.embedding_model = embedding_model

        self.reranker = Reranker(
            provider=self.RERANKER_PROVIDER,
            model_name=reranker_model,
        )

    def retrieve(
        self,
        db: Session,
        query: str,
        kb_id: Optional[int] = None,
        allowed_kb_ids: Optional[List[int]] = None,
        top_k: int = 10,
    ) -> List[Dict[str, Any]]:
        """Return expanded retrieval results. Kept for backward compatibility."""
        docs, _ = self.retrieve_with_diagnostics(
            db=db,
            query=query,
            kb_id=kb_id,
            allowed_kb_ids=allowed_kb_ids,
            top_k=top_k,
        )
        return docs

    def retrieve_with_diagnostics(
        self,
        db: Session,
        query: str,
        kb_id: Optional[int] = None,
        allowed_kb_ids: Optional[List[int]] = None,
        top_k: int = 10,
    ) -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
        """
        Hybrid retrieval with diagnostics.

        Diagnostics are intentionally rule-based and cheap, so they can be used
        in both production metadata and offline regression evaluation.
        """
        started_at = time.perf_counter()
        query_variants = self._build_query_variants(query)
        semantic_docs: List[Dict[str, Any]] = []
        keyword_docs: List[Dict[str, Any]] = []
        semantic_errors: List[str] = []

        for variant_index, variant in enumerate(query_variants):
            variant_top_k = top_k * 2 if variant_index == 0 else top_k
            try:
                variant_docs = self._semantic_retrieve(
                    db=db,
                    query=variant,
                    kb_id=kb_id,
                    allowed_kb_ids=allowed_kb_ids,
                    top_k=variant_top_k,
                )
                for item in variant_docs:
                    item["query_variant"] = variant
                semantic_docs.extend(variant_docs)
            except Exception as exc:
                semantic_errors.append(str(exc))

            variant_keyword_docs = self._keyword_retrieve(
                db=db,
                query=variant,
                kb_id=kb_id,
                allowed_kb_ids=allowed_kb_ids,
                top_k=variant_top_k,
            )
            for item in variant_keyword_docs:
                item["query_variant"] = variant
            keyword_docs.extend(variant_keyword_docs)

        fused_docs = self._rrf_fuse([semantic_docs, keyword_docs], top_k=top_k)
        file_cache: Dict[int, Optional[File]] = {}
        chunk_cache: Dict[int, Optional[DocumentChunk]] = {}
        expanded_docs = [
            self._expand_chunk(db, item, file_cache=file_cache, chunk_cache=chunk_cache)
            for item in fused_docs
        ]

        elapsed_ms = int((time.perf_counter() - started_at) * 1000)
        diagnostics = self._build_retrieval_diagnostics(
            query=query,
            query_variants=query_variants,
            semantic_docs=semantic_docs,
            keyword_docs=keyword_docs,
            fused_docs=fused_docs,
            expanded_docs=expanded_docs,
            semantic_errors=semantic_errors,
            elapsed_ms=elapsed_ms,
        )
        return expanded_docs, diagnostics

    def _base_chunk_query(
        self,
        db: Session,
        kb_id: Optional[int] = None,
        allowed_kb_ids: Optional[List[int]] = None,
    ):
        query = (
            db.query(DocumentChunk)
            .join(File, DocumentChunk.file_id == File.id)
            .filter(or_(DocumentChunk.chunk_type == "child", DocumentChunk.chunk_type.is_(None)))
        )
        if kb_id:
            query = query.filter(File.kb_id == kb_id)
        elif allowed_kb_ids is not None:
            query = query.filter(File.kb_id.in_(allowed_kb_ids) if allowed_kb_ids else False)
        return query

    def _semantic_retrieve(
        self,
        db: Session,
        query: str,
        kb_id: Optional[int] = None,
        allowed_kb_ids: Optional[List[int]] = None,
        top_k: int = 20,
    ) -> List[Dict[str, Any]]:
        query_embedding = EmbeddingFactory.embed_query(
            self.embedding_client,
            self.embedding_model,
            query,
        )

        chunks = (
            self._base_chunk_query(db, kb_id, allowed_kb_ids)
            .filter(DocumentChunk.embedding.isnot(None))
            .order_by(DocumentChunk.embedding.cosine_distance(query_embedding))
            .limit(top_k)
            .all()
        )

        results = []
        for rank, chunk in enumerate(chunks, start=1):
            score = 0.0
            if chunk.embedding is not None:
                a = np.array(chunk.embedding)
                b = np.array(query_embedding)
                denominator = np.linalg.norm(a) * np.linalg.norm(b)
                score = float(np.dot(a, b) / denominator) if denominator else 0.0
            results.append({
                "chunk": chunk,
                "rank": rank,
                "vector_score": score,
                "keyword_score": 0.0,
                "retrieval_source": "semantic",
            })
        return results

    def _keyword_retrieve(
        self,
        db: Session,
        query: str,
        kb_id: Optional[int] = None,
        allowed_kb_ids: Optional[List[int]] = None,
        top_k: int = 20,
    ) -> List[Dict[str, Any]]:
        tokens = [token for token in self._tokenize_query(query) if len(token) >= 2]
        tokens = tokens[: self.MAX_KEYWORD_TOKENS]
        if not tokens:
            return []

        filters = []
        for token in tokens:
            pattern = f"%{token}%"
            filters.append(DocumentChunk.content.ilike(pattern))
            filters.append(DocumentChunk.heading_path.ilike(pattern))
            filters.append(File.file_name.ilike(pattern))

        chunks = (
            self._base_chunk_query(db, kb_id, allowed_kb_ids)
            .filter(or_(*filters))
            .limit(top_k * 4)
            .all()
        )

        scored: List[Tuple[float, DocumentChunk]] = []
        for chunk in chunks:
            text = f"{chunk.content or ''} {chunk.heading_path or ''} {chunk.file.file_name if chunk.file else ''}".lower()
            score = sum(text.count(token.lower()) for token in tokens)
            exact_bonus = 2.0 if query and query.lower() in text else 0.0
            if score > 0 or exact_bonus > 0:
                scored.append((float(score) + exact_bonus, chunk))

        scored.sort(key=lambda item: item[0], reverse=True)
        return [
            {
                "chunk": chunk,
                "rank": rank,
                "vector_score": 0.0,
                "keyword_score": score,
                "retrieval_source": "keyword",
            }
            for rank, (score, chunk) in enumerate(scored[:top_k], start=1)
        ]

    @staticmethod
    def _tokenize_query(query: str) -> List[str]:
        query = str(query or "").strip()
        english = re.findall(r"[A-Za-z0-9_]{2,}", query)
        chinese = re.findall(r"[\u4e00-\u9fff]{2,}", query)
        windows = []
        for text in chinese:
            for size in (2, 3, 4):
                windows.extend(text[i:i + size] for i in range(0, max(len(text) - size + 1, 0)))
        return list(dict.fromkeys(english + chinese + windows))

    def _build_query_variants(self, query: str) -> List[str]:
        """Cheap query expansion for retrieval; no LLM call, no latency spike."""
        raw = str(query or "").strip()
        if not raw:
            return []

        variants = [raw]
        cleaned = re.sub(r"[？?！!。,.，；;：:、\s]+", " ", raw).strip()
        cleaned = re.sub(r"(请|帮我|一下|介绍|总结|有哪些|是什么|为什么|怎么|如何)", " ", cleaned).strip()
        cleaned = re.sub(r"\s+", " ", cleaned)
        if cleaned and cleaned != raw:
            variants.append(cleaned)

        chinese_terms = [
            item for item in re.findall(r"[\u4e00-\u9fff]{2,}", cleaned or raw)
            if len(item) >= 2
        ]
        if chinese_terms:
            focus = " ".join(chinese_terms[:4]).strip()
            if focus and focus not in variants:
                variants.append(focus)

        return list(dict.fromkeys(variants))[: self.MAX_QUERY_VARIANTS]

    def _rrf_fuse(
        self,
        ranked_lists: List[List[Dict[str, Any]]],
        top_k: int,
        k: int = RRF_K,
    ) -> List[Dict[str, Any]]:
        fused: Dict[int, Dict[str, Any]] = {}
        for docs in ranked_lists:
            for item in docs:
                chunk = item["chunk"]
                source = item.get("retrieval_source") or "unknown"
                if chunk.id not in fused:
                    fused[chunk.id] = {
                        **item,
                        "rrf_score": 0.0,
                        "retrieval_sources": set(),
                        "query_variants": set(),
                    }
                fused_item = fused[chunk.id]
                source_weight = self.SOURCE_WEIGHTS.get(source, 1.0)
                fused_item["rrf_score"] += source_weight / (k + item["rank"])
                fused_item["vector_score"] = max(fused_item.get("vector_score", 0.0), item.get("vector_score", 0.0))
                fused_item["keyword_score"] = max(fused_item.get("keyword_score", 0.0), item.get("keyword_score", 0.0))
                fused_item["retrieval_sources"].add(source)
                if item.get("query_variant"):
                    fused_item["query_variants"].add(item["query_variant"])

        results = sorted(
            fused.values(),
            key=lambda item: (
                item["rrf_score"],
                item.get("vector_score", 0.0),
                item.get("keyword_score", 0.0),
            ),
            reverse=True,
        )
        for rank, item in enumerate(results, start=1):
            item["rank"] = rank
            item["retrieval_sources"] = sorted(source for source in item["retrieval_sources"] if source)
            item["query_variants"] = sorted(item["query_variants"])
        return results[:top_k]

    def _expand_chunk(
        self,
        db: Session,
        item: Dict[str, Any],
        file_cache: Optional[Dict[int, Optional[File]]] = None,
        chunk_cache: Optional[Dict[int, Optional[DocumentChunk]]] = None,
    ) -> Dict[str, Any]:
        chunk = item["chunk"]
        parent = None
        if chunk.parent_chunk_id:
            if chunk_cache is not None and chunk.parent_chunk_id in chunk_cache:
                parent = chunk_cache[chunk.parent_chunk_id]
            else:
                parent = db.query(DocumentChunk).filter(DocumentChunk.id == chunk.parent_chunk_id).first()
                if chunk_cache is not None:
                    chunk_cache[chunk.parent_chunk_id] = parent
        if file_cache is not None and chunk.file_id in file_cache:
            db_file = file_cache[chunk.file_id]
        else:
            db_file = db.query(File).filter(File.id == chunk.file_id).first()
            if file_cache is not None:
                file_cache[chunk.file_id] = db_file
        expanded_content = parent.content if parent else chunk.content

        return {
            "chunk_id": chunk.id,
            "parent_chunk_id": chunk.parent_chunk_id,
            "file_id": chunk.file_id,
            "file_name": db_file.file_name if db_file else None,
            "content": chunk.content,
            "expanded_content": expanded_content,
            "chunk_index": chunk.chunk_index,
            "chunk_type": chunk.chunk_type,
            "heading_path": chunk.heading_path,
            "token_count": chunk.token_count,
            "page_num": chunk.page_num,
            "vector_score": item.get("vector_score", 0.0),
            "keyword_score": item.get("keyword_score", 0.0),
            "rrf_score": item.get("rrf_score", 0.0),
            "rank": item.get("rank"),
            "retrieval_sources": item.get("retrieval_sources", []),
            "query_variants": item.get("query_variants", []),
            "source_label": RAGPipeline._source_label(db_file, chunk),
        }

    @staticmethod
    def _source_label(db_file: Optional[File], chunk: DocumentChunk) -> str:
        parts = []
        if db_file:
            parts.append(db_file.file_name)
        if chunk.heading_path:
            parts.append(chunk.heading_path)
        if chunk.page_num:
            parts.append(f"第 {chunk.page_num} 页")
        return " / ".join(parts) if parts else f"chunk:{chunk.id}"

    def rerank_results(
        self,
        query: str,
        documents: List[Dict[str, Any]],
        top_k: int = 5,
    ) -> List[Dict[str, Any]]:
        return self.reranker.rerank(query, documents, top_k)

    def build_prompt(
        self,
        query: str,
        context_docs: List[Dict[str, Any]],
        history: Optional[List[Dict[str, str]]] = None,
        answer_style: Optional[str] = None,
    ) -> List[Dict[str, str]]:
        context_text = "\n\n".join([
            (
                f"[文档片段 {i + 1}] 来源：{doc.get('source_label') or doc.get('file_name') or doc.get('file_id')}\n"
                f"{self._compact_context_text(doc.get('expanded_content') or doc.get('content'))}"
            )
            for i, doc in enumerate(context_docs)
        ])

        system_prompt = (
            "你是一个专业、谨慎的知识库问答助手。"
            "请严格基于参考文档回答用户问题，不要编造文档外信息。"
            "如果参考文档不足以回答，请明确说明缺少哪些信息。"
            "回答时尽量标注引用来源，例如 [文档片段 1]。"
            "如果多个片段互相矛盾，请说明差异并优先引用更具体的来源。"
            "不要每次都使用完全相同的句式；可以在不改变事实和引用依据的前提下，调整表述、组织顺序和概括角度。"
            "回答应自然、简洁、有重点，避免像模板一样复述。"
        )
        if answer_style:
            system_prompt += f"本次回答请采用以下组织方式：{answer_style}"

        messages = [{"role": "system", "content": system_prompt}]
        if history:
            for item in history:
                if item.get("role") in ("user", "assistant") and item.get("content"):
                    messages.append({"role": item["role"], "content": item["content"]})

        reference_limit = 600
        user_prompt = (
            f"参考文档：\n{context_text[:reference_limit * max(1, len(context_docs))]}\n\n"
            f"用户问题：{query}\n\n"
            "请基于参考文档回答问题。"
        )
        messages.append({"role": "user", "content": user_prompt})
        return messages

    def generate(
        self,
        messages: List[Dict[str, str]],
        temperature: float = 0.72,
        max_tokens: int = 1200,
    ) -> str:
        response = LLMFactory.chat(
            self.llm_client,
            model=self.llm_model,
            messages=messages,
            temperature=temperature,
            max_tokens=max_tokens,
            presence_penalty=0.15,
            frequency_penalty=0.12,
        )
        return response.choices[0].message.content

    def run(
        self,
        db: Session,
        query: str,
        kb_id: Optional[int] = None,
        allowed_kb_ids: Optional[List[int]] = None,
        retrieve_top_k: int = DEFAULT_RETRIEVE_TOP_K,
        rerank_top_k: int = DEFAULT_RERANK_TOP_K,
        history: Optional[List[Dict[str, str]]] = None,
        answer_style: Optional[str] = None,
    ) -> Dict[str, Any]:
        total_started_at = time.perf_counter()
        docs, retrieval_diagnostics = self.retrieve_with_diagnostics(
            db=db,
            query=query,
            kb_id=kb_id,
            allowed_kb_ids=allowed_kb_ids,
            top_k=retrieve_top_k,
        )
        if not docs:
            return {
                "answer": "未在知识库中找到相关信息。你可以换一种问法，或确认相关文档是否已完成解析和向量化。",
                "references": [],
                "context": "",
                "diagnostics": retrieval_diagnostics,
                "quality": {
                    "citation_count": 0,
                    "has_context": False,
                    "reference_coverage": 0.0,
                    "risk_level": "high",
                    "warnings": ["未检索到可用片段"],
                },
            }

        rerank_started_at = time.perf_counter()
        reranked_docs = self.rerank_results(query, docs, top_k=rerank_top_k)
        rerank_elapsed_ms = int((time.perf_counter() - rerank_started_at) * 1000)
        references = self._format_references(reranked_docs)
        quality = self._score_context_quality(query, reranked_docs)
        diagnostics = {
            **retrieval_diagnostics,
            "rerank_elapsed_ms": rerank_elapsed_ms,
            "reranked_count": len(reranked_docs),
            "final_source_distribution": self._source_distribution(reranked_docs),
        }

        messages = self.build_prompt(query, reranked_docs, history=history, answer_style=answer_style)
        generate_started_at = time.perf_counter()
        answer = self.generate(messages)
        generate_elapsed_ms = int((time.perf_counter() - generate_started_at) * 1000)
        total_elapsed_ms = int((time.perf_counter() - total_started_at) * 1000)
        diagnostics["generate_elapsed_ms"] = generate_elapsed_ms
        diagnostics["total_elapsed_ms"] = total_elapsed_ms

        return {
            "answer": answer,
            "references": references,
            "context": "\n\n".join([item.get("expanded_content") or item["content"] for item in reranked_docs]),
            "diagnostics": diagnostics,
            "quality": quality,
        }

    def evaluate_retrieval(
        self,
        db: Session,
        query: str,
        kb_id: Optional[int] = None,
        allowed_kb_ids: Optional[List[int]] = None,
        expected_file_ids: Optional[List[int]] = None,
        expected_chunk_ids: Optional[List[int]] = None,
        expected_keywords: Optional[List[str]] = None,
        retrieve_top_k: int = 20,
        rerank_top_k: int = 10,
    ) -> Dict[str, Any]:
        """Evaluate retrieval only. No LLM call and no conversation write."""
        expected_file_ids = expected_file_ids or []
        expected_chunk_ids = expected_chunk_ids or []
        expected_keywords = expected_keywords or []

        retrieved_docs, diagnostics = self.retrieve_with_diagnostics(
            db=db,
            query=query,
            kb_id=kb_id,
            allowed_kb_ids=allowed_kb_ids,
            top_k=retrieve_top_k,
        )
        rerank_started_at = time.perf_counter()
        reranked_docs = self.rerank_results(query, retrieved_docs, top_k=rerank_top_k)
        diagnostics["rerank_elapsed_ms"] = int((time.perf_counter() - rerank_started_at) * 1000)
        diagnostics["reranked_count"] = len(reranked_docs)
        diagnostics["final_source_distribution"] = self._source_distribution(reranked_docs)
        references = self._format_references(reranked_docs)

        expected_file_set = set(expected_file_ids)
        expected_chunk_set = set(expected_chunk_ids)
        file_hit_ranks = [
            idx
            for idx, doc in enumerate(reranked_docs, start=1)
            if doc.get("file_id") in expected_file_set
        ]
        chunk_hit_ranks = [
            idx
            for idx, doc in enumerate(reranked_docs, start=1)
            if doc.get("chunk_id") in expected_chunk_set
            or doc.get("parent_chunk_id") in expected_chunk_set
        ]

        keyword_hits = []
        for keyword in expected_keywords:
            hit_rank = None
            for idx, doc in enumerate(reranked_docs, start=1):
                text = f"{doc.get('content') or ''}\n{doc.get('expanded_content') or ''}"
                if keyword and keyword in text:
                    hit_rank = idx
                    break
            if hit_rank is not None:
                keyword_hits.append({"keyword": keyword, "rank": hit_rank})

        expected_file_total = len(expected_file_set)
        expected_chunk_total = len(expected_chunk_set)
        expected_keyword_total = len(set(expected_keywords))
        keyword_ranks = [item["rank"] for item in keyword_hits]
        context_quality = self._score_context_quality(query, reranked_docs)

        metrics = {
            "file_recall_at_5": self._recall_at(file_hit_ranks, 5, expected_file_total),
            "file_recall_at_10": self._recall_at(file_hit_ranks, 10, expected_file_total),
            "file_mrr": self._mrr(file_hit_ranks),
            "chunk_recall_at_5": self._recall_at(chunk_hit_ranks, 5, expected_chunk_total),
            "chunk_recall_at_10": self._recall_at(chunk_hit_ranks, 10, expected_chunk_total),
            "chunk_mrr": self._mrr(chunk_hit_ranks),
            "keyword_recall_at_5": self._recall_at(keyword_ranks, 5, expected_keyword_total),
            "keyword_recall_at_10": self._recall_at(keyword_ranks, 10, expected_keyword_total),
            "context_precision_proxy": context_quality["reference_coverage"],
            "context_support_score": context_quality["support_score"],
        }

        return {
            "question": query,
            "retrieved_count": len(retrieved_docs),
            "reranked_count": len(reranked_docs),
            "references": references,
            "metrics": metrics,
            "hits": {
                "file_hit_ranks": file_hit_ranks,
                "chunk_hit_ranks": chunk_hit_ranks,
                "keyword_hits": keyword_hits,
            },
            "diagnostics": diagnostics,
            "quality": context_quality,
        }

    @staticmethod
    def _recall_at(ranks: List[int], k: int, total: int) -> float:
        if total <= 0:
            return 0.0
        return len([rank for rank in ranks if rank <= k]) / total

    @staticmethod
    def _mrr(ranks: List[int]) -> float:
        return 1.0 / min(ranks) if ranks else 0.0

    def _build_retrieval_diagnostics(
        self,
        query: str,
        query_variants: List[str],
        semantic_docs: List[Dict[str, Any]],
        keyword_docs: List[Dict[str, Any]],
        fused_docs: List[Dict[str, Any]],
        expanded_docs: List[Dict[str, Any]],
        semantic_errors: List[str],
        elapsed_ms: int,
    ) -> Dict[str, Any]:
        fused_source_distribution = self._source_distribution(expanded_docs)
        no_parent_count = len([item for item in expanded_docs if item.get("parent_chunk_id") is None])
        top_semantic = self._preview_ranked_docs(semantic_docs[:5])
        top_keyword = self._preview_ranked_docs(keyword_docs[:5])
        warnings = []
        if not semantic_docs:
            warnings.append(
                "语义召回为空：可能是文档未完成向量化、切换 embedding 模型后未重建索引，或向量库/维度配置不一致。"
            )
        if no_parent_count:
            warnings.append("部分片段没有 parent_chunk_id，旧文档建议重新解析以获得 Small-to-Big 上下文。")
        return {
            "query": query,
            "query_variants": query_variants,
            "retrieval_elapsed_ms": elapsed_ms,
            "semantic_candidate_count": len(semantic_docs),
            "keyword_candidate_count": len(keyword_docs),
            "fused_count": len(fused_docs),
            "source_distribution": fused_source_distribution,
            "semantic_errors": semantic_errors,
            "top_semantic_candidates": top_semantic,
            "top_keyword_candidates": top_keyword,
            "no_parent_chunk_count": no_parent_count,
            "warnings": warnings,
            "small_to_big_warning": (
                "部分片段没有 parent_chunk_id，可能是旧文档未重新解析，Small-to-Big 效果会打折。"
                if no_parent_count else None
            ),
        }

    @staticmethod
    def _preview_ranked_docs(items: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        previews = []
        for item in items:
            chunk = item.get("chunk")
            if not chunk:
                continue
            previews.append({
                "chunk_id": chunk.id,
                "file_id": chunk.file_id,
                "rank": item.get("rank"),
                "vector_score": item.get("vector_score"),
                "keyword_score": item.get("keyword_score"),
                "source": item.get("retrieval_source"),
                "snippet": (chunk.content or "")[:180],
            })
        return previews

    @staticmethod
    def _source_distribution(docs: List[Dict[str, Any]]) -> Dict[str, int]:
        counter: Counter[str] = Counter()
        for doc in docs:
            sources = doc.get("retrieval_sources") or []
            if not sources and doc.get("retrieval_source"):
                sources = [doc["retrieval_source"]]
            for source in sources:
                counter[source] += 1
        return dict(counter)

    def _score_context_quality(self, query: str, docs: List[Dict[str, Any]]) -> Dict[str, Any]:
        query_tokens = set(self._tokenize_query(query))
        if not docs:
            return {
                "citation_count": 0,
                "has_context": False,
                "reference_coverage": 0.0,
                "support_score": 0.0,
                "risk_level": "high",
                "warnings": ["未检索到上下文"],
            }

        supported = 0
        for doc in docs:
            text = " ".join([
                str(doc.get("content") or ""),
                str(doc.get("expanded_content") or ""),
                str(doc.get("heading_path") or ""),
                str(doc.get("file_name") or ""),
            ])
            doc_tokens = set(self._tokenize_query(text))
            if query_tokens and query_tokens & doc_tokens:
                supported += 1

        reference_coverage = supported / len(docs)
        avg_rerank = np.mean([float(doc.get("rerank_score") or 0.0) for doc in docs]) if docs else 0.0
        avg_rrf = np.mean([float(doc.get("rrf_score") or 0.0) for doc in docs]) if docs else 0.0
        support_score = float(min(1.0, reference_coverage * 0.75 + max(avg_rerank, 0.0) * 0.15 + avg_rrf * 3.0))

        warnings = []
        if reference_coverage < 0.35:
            warnings.append("问题词与最终引用重合度较低，可能需要改写问题或补充知识库。")
        if any(doc.get("parent_chunk_id") is None for doc in docs):
            warnings.append("存在旧切片未关联父块，建议重新解析文档以获得更完整上下文。")

        if support_score >= 0.65:
            risk_level = "low"
        elif support_score >= 0.35:
            risk_level = "medium"
        else:
            risk_level = "high"

        return {
            "citation_count": len(docs),
            "has_context": True,
            "reference_coverage": round(reference_coverage, 4),
            "support_score": round(support_score, 4),
            "avg_rerank_score": round(float(avg_rerank), 6),
            "avg_rrf_score": round(float(avg_rrf), 6),
            "risk_level": risk_level,
            "warnings": warnings,
        }

    @staticmethod
    def _format_references(docs: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        references = []
        for idx, doc in enumerate(docs, start=1):
            snippet = (doc.get("expanded_content") or doc.get("content") or "").strip()
            references.append({
                "index": idx,
                "chunk_id": doc.get("chunk_id"),
                "parent_chunk_id": doc.get("parent_chunk_id"),
                "file_id": doc.get("file_id"),
                "file_name": doc.get("file_name"),
                "heading_path": doc.get("heading_path"),
                "page_num": doc.get("page_num"),
                "vector_score": doc.get("vector_score"),
                "keyword_score": doc.get("keyword_score"),
                "rrf_score": doc.get("rrf_score"),
                "retrieval_sources": doc.get("retrieval_sources", []),
                "query_variants": doc.get("query_variants", []),
                "rerank_score": doc.get("rerank_score"),
                "source_label": doc.get("source_label"),
                "snippet": snippet[:1800],
            })
        return references

    @classmethod
    def _compact_context_text(cls, text: Optional[str]) -> str:
        raw = str(text or "").strip()
        if len(raw) <= cls.CONTEXT_CHAR_LIMIT:
            return raw
        head = raw[: int(cls.CONTEXT_CHAR_LIMIT * 0.7)].rstrip()
        tail = raw[-int(cls.CONTEXT_CHAR_LIMIT * 0.3):].lstrip()
        return f"{head}\n…\n{tail}"
