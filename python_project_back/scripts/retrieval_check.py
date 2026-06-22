"""Quick RAG retrieval diagnostic.

Usage:
  python scripts/retrieval_check.py --query "你的问题" --kb-id 1
"""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(errors="replace")

from ai.rag_pipeline import RAGPipeline
from core.settings import settings
from utils.db import SessionLocal


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--query", required=True)
    parser.add_argument("--kb-id", type=int, default=None)
    parser.add_argument("--top-k", type=int, default=8)
    parser.add_argument("--expected-file-id", type=int, action="append", default=[])
    parser.add_argument("--expected-chunk-id", type=int, action="append", default=[])
    parser.add_argument("--expected-keyword", action="append", default=[])
    parser.add_argument("--min-context-score", type=float, default=None)
    args = parser.parse_args()

    pipeline = RAGPipeline(
        llm_provider=settings.LLM_PROVIDER,
        llm_model=settings.LLM_MODEL,
        embedding_provider=settings.EMBEDDING_PROVIDER,
        embedding_model=settings.EMBEDDING_MODEL,
        llm_api_key=settings.LLM_API_KEY,
        llm_base_url=settings.LLM_BASE_URL,
        embedding_api_key=settings.EMBEDDING_API_KEY,
        embedding_base_url=settings.EMBEDDING_BASE_URL,
    )
    db = SessionLocal()
    try:
        payload = pipeline.evaluate_retrieval(
            db,
            args.query,
            kb_id=args.kb_id,
            expected_file_ids=args.expected_file_id,
            expected_chunk_ids=args.expected_chunk_id,
            expected_keywords=args.expected_keyword,
            retrieve_top_k=max(args.top_k * 2, args.top_k),
            rerank_top_k=args.top_k,
        )
        print(json.dumps(payload, ensure_ascii=False, indent=2))
        if args.min_context_score is not None:
            score = payload.get("metrics", {}).get("context_support_score", 0.0)
            if score < args.min_context_score:
                raise SystemExit(f"context_support_score {score} < {args.min_context_score}")
    finally:
        db.close()


if __name__ == "__main__":
    main()
