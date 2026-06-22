"""RAG/RAGS style offline evaluation.

Default mode evaluates retrieval only:
- no LLM call
- no conversation history write
- suitable for frequent regression checks

Use --with-answer when you also want to call the LLM and score answer keywords.
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime
from pathlib import Path
from statistics import mean
from typing import Any, Dict, List, Optional

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(errors="replace")

from ai.rag_pipeline import RAGPipeline
from core.settings import settings
from services.config_service import ConfigService
from services.kb_service import KBService
from services.rag_service import RAGService
from utils.db import SessionLocal


METRIC_KEYS = [
    "file_recall_at_5",
    "file_recall_at_10",
    "file_mrr",
    "chunk_recall_at_5",
    "chunk_recall_at_10",
    "chunk_mrr",
    "keyword_recall_at_5",
    "keyword_recall_at_10",
    "context_precision_proxy",
    "context_support_score",
]


def load_samples(path: Path) -> List[Dict[str, Any]]:
    samples = []
    with path.open("r", encoding="utf-8") as f:
        for line_no, line in enumerate(f, start=1):
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            sample = json.loads(line)
            sample.setdefault("id", f"line-{line_no}")
            samples.append(sample)
    return samples


def score_answer_keywords(answer: str, expected_keywords: List[str]) -> Dict[str, Any]:
    expected = [item for item in expected_keywords if item]
    if not expected:
        return {"score": 0.0, "matched": [], "missing": []}
    matched = [item for item in expected if item in answer]
    missing = [item for item in expected if item not in answer]
    return {
        "score": len(matched) / len(expected),
        "matched": matched,
        "missing": missing,
    }


def build_pipeline(db, user_id: int) -> RAGPipeline:
    llm_config = ConfigService.get_llm_config(db, user_id, "llm") or {}
    embedding_config = ConfigService.get_llm_config(db, user_id, "embedding") or {}
    return RAGPipeline(
        llm_provider=llm_config.get("provider", settings.LLM_PROVIDER),
        llm_model=llm_config.get("model_name", settings.LLM_MODEL),
        llm_api_key=llm_config.get("api_key", settings.LLM_API_KEY),
        llm_base_url=llm_config.get("base_url", settings.LLM_BASE_URL),
        embedding_provider=embedding_config.get("provider", settings.EMBEDDING_PROVIDER),
        embedding_model=embedding_config.get("model_name", settings.EMBEDDING_MODEL),
        embedding_api_key=embedding_config.get("api_key", settings.EMBEDDING_API_KEY),
        embedding_base_url=embedding_config.get("base_url", settings.EMBEDDING_BASE_URL),
    )


def safe_mean(values: List[Optional[float]]) -> float:
    nums = [float(item) for item in values if item is not None]
    return mean(nums) if nums else 0.0


def aggregate(rows: List[Dict[str, Any]]) -> Dict[str, Any]:
    summary: Dict[str, Any] = {"samples": len(rows)}
    for key in METRIC_KEYS:
        summary[f"avg_{key}"] = safe_mean([row["retrieval"]["metrics"].get(key) for row in rows])

    answer_scores = [
        row.get("answer_eval", {}).get("answer_keyword_score")
        for row in rows
        if row.get("answer_eval")
    ]
    if answer_scores:
        summary["avg_answer_keyword_score"] = safe_mean(answer_scores)

    latency_values = [
        row["retrieval"].get("diagnostics", {}).get("retrieval_elapsed_ms")
        for row in rows
    ]
    summary["avg_retrieval_elapsed_ms"] = round(safe_mean(latency_values), 2)

    risk_counter: Dict[str, int] = {}
    for row in rows:
        risk = row["retrieval"].get("quality", {}).get("risk_level", "unknown")
        risk_counter[risk] = risk_counter.get(risk, 0) + 1
    summary["risk_distribution"] = risk_counter
    return summary


def build_rags_report(rows: List[Dict[str, Any]]) -> Dict[str, Any]:
    """A lightweight local RAGS/RAGAS-like report without extra dependencies."""
    summary = aggregate(rows)
    summary["rags"] = {
        "retrieval_score": round(
            (
                summary.get("avg_keyword_recall_at_10", 0.0)
                + summary.get("avg_file_recall_at_10", 0.0)
                + summary.get("avg_chunk_recall_at_10", 0.0)
                + summary.get("avg_context_support_score", 0.0)
            )
            / 4,
            4,
        ),
        "context_score": round(
            (
                summary.get("avg_context_precision_proxy", 0.0)
                + summary.get("avg_context_support_score", 0.0)
            )
            / 2,
            4,
        ),
        "answer_score": round(summary.get("avg_answer_keyword_score", 0.0), 4),
    }

    warnings = []
    for row in rows:
        for warning in row["retrieval"].get("quality", {}).get("warnings", []):
            warnings.append({"id": row["id"], "warning": warning})
        small_to_big = row["retrieval"].get("diagnostics", {}).get("small_to_big_warning")
        if small_to_big:
            warnings.append({"id": row["id"], "warning": small_to_big})

    return {
        "created_at": datetime.now().isoformat(timespec="seconds"),
        "summary": summary,
        "warnings": warnings,
        "rows": rows,
    }


def fail_if_below_thresholds(report: Dict[str, Any], args) -> None:
    rags = report["summary"]["rags"]
    failures = []
    if args.min_retrieval_score is not None and rags["retrieval_score"] < args.min_retrieval_score:
        failures.append(f"retrieval_score {rags['retrieval_score']} < {args.min_retrieval_score}")
    if args.min_context_score is not None and rags["context_score"] < args.min_context_score:
        failures.append(f"context_score {rags['context_score']} < {args.min_context_score}")
    if args.min_answer_score is not None and rags["answer_score"] < args.min_answer_score:
        failures.append(f"answer_score {rags['answer_score']} < {args.min_answer_score}")
    if failures:
        raise SystemExit("RAG evaluation failed: " + "; ".join(failures))


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--samples", required=True, help="JSONL samples path")
    parser.add_argument("--user-id", type=int, default=1, help="User id for config/resource scope")
    parser.add_argument("--retrieve-top-k", type=int, default=20)
    parser.add_argument("--rerank-top-k", type=int, default=10)
    parser.add_argument("--with-answer", action="store_true", help="Also call the LLM and score answer keywords")
    parser.add_argument("--output", default=None, help="Optional JSON report output path")
    parser.add_argument("--min-retrieval-score", type=float, default=None)
    parser.add_argument("--min-context-score", type=float, default=None)
    parser.add_argument("--min-answer-score", type=float, default=None)
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    samples = load_samples(Path(args.samples))
    db = SessionLocal()
    rows: List[Dict[str, Any]] = []
    try:
        pipeline = build_pipeline(db, args.user_id)
        allowed_kb_ids = [item["id"] for item in KBService.list_kbs(db, args.user_id)]

        for sample in samples:
            retrieval = pipeline.evaluate_retrieval(
                db=db,
                query=sample["question"],
                kb_id=sample.get("kb_id"),
                allowed_kb_ids=allowed_kb_ids,
                expected_file_ids=sample.get("expected_file_ids", []),
                expected_chunk_ids=sample.get("expected_chunk_ids", []),
                expected_keywords=sample.get("expected_keywords", []),
                retrieve_top_k=args.retrieve_top_k,
                rerank_top_k=args.rerank_top_k,
            )
            row: Dict[str, Any] = {
                "id": sample.get("id"),
                "question": sample["question"],
                "retrieval": retrieval,
            }

            if args.with_answer:
                result = RAGService.chat(
                    db=db,
                    user_id=args.user_id,
                    query=sample["question"],
                    kb_id=sample.get("kb_id"),
                )
                answer_eval = score_answer_keywords(
                    result.get("answer", ""),
                    sample.get("expected_answer_keywords", sample.get("expected_keywords", [])),
                )
                row["answer"] = result.get("answer")
                row["answer_eval"] = {
                    "answer_keyword_score": answer_eval["score"],
                    "matched_keywords": answer_eval["matched"],
                    "missing_keywords": answer_eval["missing"],
                }
            rows.append(row)
    finally:
        db.close()

    report = build_rags_report(rows)
    payload = json.dumps(report, ensure_ascii=False, indent=2)
    if args.output:
        output_path = Path(args.output)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(payload, encoding="utf-8")
    print(payload)
    fail_if_below_thresholds(report, args)


if __name__ == "__main__":
    main()
