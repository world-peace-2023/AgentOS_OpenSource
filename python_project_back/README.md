# AI Agent Backend

FastAPI backend for the RAG Text2SQL AI Agent project.

## Requirements

- Python 3.11+
- PostgreSQL with pgvector extension recommended
- Redis
- MinIO
- OpenAI-compatible LLM and Embedding endpoints

## Setup

Create the environment file:

```powershell
Copy-Item .env.example .env
```

Install dependencies:

```powershell
pip install -r requirements.txt
```

Initialize database tables for the current legacy flow:

```powershell
python scripts/init_db.py
```

Run the API service:

```powershell
python main.py
```

Development docs are available when `DEBUG=true`:

```text
http://localhost:8000/docs
```

Unified Agent endpoints:

```text
POST /agent/chat
POST /agent/chat/stream
```

The first Agent router is intentionally simple:

- `data_source_id` routes to Text2SQL.
- `kb_id` routes to RAG.
- `force_intent` can force `rag`, `text2sql`, or `chat`.
- Requests without explicit context route to plain chat.

## Smoke Check

Use the lightweight smoke check after structural changes:

```powershell
python scripts/smoke_check.py
```

It imports the FastAPI app and prints registered routes. This catches broken imports and route registration issues before starting deeper work.

## RAG Evaluation

Run a single retrieval diagnostic:

```powershell
python scripts/retrieval_check.py --query "数据挖掘有哪些常见方法" --kb-id 1 --expected-keyword 数据挖掘 --top-k 5
```

Run the lightweight RAGS/RAGAS-style regression report:

```powershell
python evals/rag_eval.py --samples evals/rag_eval_samples.example.jsonl --user-id 3 --output reports/rag_eval.json
```

Useful report fields:

- `summary.rags.retrieval_score`: retrieval quality summary.
- `summary.rags.context_score`: context support summary.
- `diagnostics.source_distribution`: semantic/keyword contribution.
- `diagnostics.warnings`: embedding or Small-to-Big warnings.

## Text2SQL Safety Check

Text2SQL SQL execution is guarded by `ai.sql_guard.SQLGuard`. It allows only conservative read-only `SELECT` / read-only `WITH` queries, blocks stacked SQL, write keywords, dangerous functions, system schemas, and adds row limits before execution.

Run the guard smoke check:

```powershell
python scripts/sql_guard_check.py
```

## Alembic

Alembic has been scaffolded for future schema migrations. The database URL is loaded from `core.settings`.

Create a migration:

```powershell
alembic revision --autogenerate -m "describe change"
```

Apply migrations:

```powershell
alembic upgrade head
```

Check current migration:

```powershell
alembic current
```

The existing `scripts/init_db.py` is still available for the current project state. New schema changes should move toward Alembic migrations.

## Important Notes

- `utils.minio_util` creates the MinIO client at import time, but bucket existence is checked lazily before upload. This keeps app imports usable even when MinIO is not running.
- `utils.redis_util` falls back to in-memory storage when Redis is unavailable during local development.
- `requirements.txt` is currently encoded as UTF-16 LE. Keep that in mind when editing it with tools that expect UTF-8.
