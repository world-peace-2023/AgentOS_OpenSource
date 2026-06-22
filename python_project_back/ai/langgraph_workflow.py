"""
LangGraph 工作流编排
使用 langgraph 实现 RAG、text2SQL 等核心流程的状态机编排
"""
from typing import TypedDict, List, Dict, Any, Optional
from time import perf_counter
from langgraph.graph import StateGraph, END

from core.exceptions import BizException


# ==================== 状态定义 ====================

class RAGState(TypedDict):
    """RAG 工作流状态"""
    query: str
    kb_id: Optional[int]
    user_id: int
    retrieved_docs: List[Dict[str, Any]]
    reranked_docs: List[Dict[str, Any]]
    context: str
    answer: str
    error: Optional[str]
    completed: bool


class Text2SQLState(TypedDict):
    """text2SQL 工作流状态"""
    natural_language: str
    data_source_id: int
    user_id: int
    schema_info: Optional[Dict[str, Any]]
    generated_sql: str
    query_result: Optional[Dict[str, Any]]
    answer: str
    error: Optional[str]
    completed: bool


# ==================== RAG 工作流 ====================

def build_rag_workflow(retriever, reranker, llm_builder, llm_generate):
    """
    构建 RAG 工作流图
    :param retriever: 检索函数 (state) -> state
    :param reranker: 重排序函数 (state) -> state
    :param llm_builder: Prompt构建函数 (state) -> state
    :param llm_generate: LLM生成函数 (state) -> state
    :return: Compiled Graph
    """
    workflow = StateGraph(RAGState)

    # 定义节点
    workflow.add_node("retrieve", retriever)
    workflow.add_node("rerank", reranker)
    workflow.add_node("build_prompt", llm_builder)
    workflow.add_node("generate", llm_generate)

    # 定义边
    workflow.set_entry_point("retrieve")
    workflow.add_edge("retrieve", "rerank")
    workflow.add_edge("rerank", "build_prompt")
    workflow.add_edge("build_prompt", "generate")
    workflow.add_edge("generate", END)

    return workflow.compile()


# ==================== text2SQL 工作流 ====================

def build_text2sql_workflow(schema_getter, sql_generator, sql_executor, result_summarizer):
    """
    构建 text2SQL 工作流图
    :param schema_getter: Schema获取函数 (state) -> state
    :param sql_generator: SQL生成函数 (state) -> state
    :param sql_executor: SQL执行函数 (state) -> state
    :param result_summarizer: 结果摘要函数 (state) -> state
    :return: Compiled Graph
    """
    workflow = StateGraph(Text2SQLState)

    workflow.add_node("get_schema", schema_getter)
    workflow.add_node("generate_sql", sql_generator)
    workflow.add_node("execute_sql", sql_executor)
    workflow.add_node("summarize", result_summarizer)

    workflow.set_entry_point("get_schema")
    workflow.add_edge("get_schema", "generate_sql")
    workflow.add_edge("generate_sql", "execute_sql")
    workflow.add_edge("execute_sql", "summarize")
    workflow.add_edge("summarize", END)

    return workflow.compile()


# ==================== 工作流执行器 ====================

class WorkflowExecutor:
    """工作流执行器"""

    @staticmethod
    def run_rag(
        query: str,
        user_id: int,
        kb_id: Optional[int],
        rag_pipeline,
        db,
        history: Optional[List[Dict[str, str]]] = None,
        allowed_kb_ids: Optional[List[int]] = None,
        answer_style: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        执行 RAG 工作流（同步简化版，不通过 LangGraph）
        """
        try:
            result = rag_pipeline.run(
                db=db,
                query=query,
                kb_id=kb_id,
                allowed_kb_ids=allowed_kb_ids,
                retrieve_top_k=rag_pipeline.DEFAULT_RETRIEVE_TOP_K,
                rerank_top_k=rag_pipeline.DEFAULT_RERANK_TOP_K,
                history=history,
                answer_style=answer_style,
            )
            return {
                "status": "completed",
                "answer": result["answer"],
                "references": result["references"],
            }
        except Exception as e:
            return {
                "status": "failed",
                "error": str(e),
                "answer": "处理过程中发生错误，请稍后重试。",
            }

    @staticmethod
    async def run_rag_stream(
        query: str,
        user_id: int,
        kb_id: Optional[int],
        rag_pipeline,
        llm_async_client,
        llm_model: str,
        db,
        history: Optional[List[Dict[str, str]]] = None,
        metadata: Optional[Dict[str, Any]] = None,
        allowed_kb_ids: Optional[List[int]] = None,
        answer_style: Optional[str] = None,
    ):
        """
        执行 RAG 流式工作流（SSE 返回）
        """
        from ai.llm_factory import LLMFactory

        # 1. 检索
        retrieval_started_at = perf_counter()
        docs, retrieval_diagnostics = rag_pipeline.retrieve_with_diagnostics(
            db,
            query,
            kb_id=kb_id,
            allowed_kb_ids=allowed_kb_ids,
            top_k=rag_pipeline.DEFAULT_RETRIEVE_TOP_K,
        )
        retrieval_elapsed_ms = int((perf_counter() - retrieval_started_at) * 1000)

        # 2. 重排序
        rerank_started_at = perf_counter()
        reranked = rag_pipeline.rerank_results(query, docs, top_k=rag_pipeline.DEFAULT_RERANK_TOP_K)
        rerank_elapsed_ms = int((perf_counter() - rerank_started_at) * 1000)
        if not reranked:
            if metadata is not None:
                metadata["references"] = []
                metadata["retrieved_count"] = len(docs)
                metadata["reranked_count"] = 0
                metadata["retrieval_sources"] = []
                metadata["diagnostics"] = {
                    **retrieval_diagnostics,
                    "retrieval_elapsed_ms": retrieval_elapsed_ms,
                    "rerank_elapsed_ms": rerank_elapsed_ms,
                }
                metadata["quality"] = {
                    "citation_count": 0,
                    "has_context": False,
                    "reference_coverage": 0.0,
                    "risk_level": "high",
                    "warnings": ["未检索到可用片段"],
                }
            yield "未在知识库中找到相关信息。你可以换一种问法，或确认相关文档是否已完成解析和向量化。"
            return

        if metadata is not None:
            metadata["references"] = rag_pipeline._format_references(reranked)
            metadata["retrieved_count"] = len(docs)
            metadata["reranked_count"] = len(reranked)
            metadata["retrieval_sources"] = sorted({
                source
                for doc in reranked
                for source in doc.get("retrieval_sources", [])
            })
            metadata["diagnostics"] = {
                **retrieval_diagnostics,
                "retrieval_elapsed_ms": retrieval_elapsed_ms,
                "rerank_elapsed_ms": rerank_elapsed_ms,
                "final_source_distribution": rag_pipeline._source_distribution(reranked),
            }
            metadata["quality"] = rag_pipeline._score_context_quality(query, reranked)

        # 3. 构建 Prompt（携带历史上下文）
        messages = rag_pipeline.build_prompt(query, reranked, history=history, answer_style=answer_style)

        # 4. 流式生成
        generate_started_at = perf_counter()
        async for delta in LLMFactory.achat_stream(
            llm_async_client,
            model=llm_model,
            messages=messages,
            temperature=0.72,
            max_tokens=1200,
            presence_penalty=0.15,
            frequency_penalty=0.12,
        ):
            yield delta
        if metadata is not None:
            metadata.setdefault("diagnostics", {})
            metadata["diagnostics"]["generate_elapsed_ms"] = int((perf_counter() - generate_started_at) * 1000)
