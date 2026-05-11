# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

freeAPI is a free LLM API aggregation platform (similar to OpenRouter) that provides unified access to multiple large language models through a single OpenAI-compatible API. Backend is Python/FastAPI with async SQLAlchemy + PostgreSQL.

## Commands

```sh
# Run all tests (with venv)
source .venv/bin/activate && pytest -v

# Run a single test file
pytest tests/test_api/test_chat.py -v

# Run a single test
pytest tests/test_api/test_chat.py::test_chat_completion -v

# Lint
ruff check .

# Run dev server
uvicorn app.main:app --reload --port 8000

# Database migration
alembic upgrade head
alembic revision --autogenerate -m "description"

# Docker (full stack)
docker compose up --build

# Install dev dependencies
pip install -e ".[dev]"
```

## Architecture

```
app/
├── main.py              # FastAPI app entry, router registration, health endpoint
├── config.py            # Pydantic Settings via env vars / .env
├── database.py          # Async SQLAlchemy engine, session factory, get_db dependency
├── models/              # SQLAlchemy ORM models (User, ApiKey, Provider, ModelEntry, UsageRecord, AuditLog)
├── schemas/             # Pydantic request/response models (auth, chat, embedding, provider)
├── api/
│   ├── auth/routes.py   # POST /auth/register, /auth/login
│   └── v1/              # POST /v1/chat/completions, /v1/embeddings, GET /v1/models, /v1/usage
├── services/
│   ├── auth.py          # Password hashing (bcrypt), JWT, user registration/login, API key lookup
│   ├── provider_registry.py  # Provider CRUD, model-to-provider mapping queries
│   ├── router.py        # Routing strategy (latency/reliability/smart), provider selection, alternatives
│   ├── quota.py         # Daily quota check/deduction, usage tracking
│   └── reputation.py    # Provider reputation scoring from uptime + success rate + latency
├── middleware/
│   ├── auth.py          # require_api_key FastAPI dependency (Bearer token or X-API-Key header)
│   ├── rate_limit.py    # In-memory TokenBucket rate limiter
│   ├── content_filter.py# Regex pattern-based content filtering (blocked + sensitive topics)
│   └── audit.py         # Request audit logging with SHA-256 request hashing
├── adapters/
│   ├── base.py          # Abstract BaseAdapter (chat_completion, embed)
│   └── openai_compat.py # OpenAI-compatible adapter via httpx (passes through to upstream)
└── scanner/
    └── validators.py    # Provider endpoint health/latency probe (3 probes, avg latency)
```

### Key patterns

- **Auth flow**: `require_api_key` dependency extracts Bearer token or `X-API-Key` header, looks up `ApiKey`→`User` in DB. Used on all v1 endpoints.
- **Routing**: `select_provider()` queries active providers + model entries, scores candidates by strategy (`smart`=0.4 reliability + 0.3 latency + 0.3 status). Falls back with `find_alternative_models()`.
- **Quota**: Per-user daily token quota. `check_and_deduct_quota` sums today's usage, rejects if over limit. Usage recorded via `record_usage()` after each request.
- **Adapter**: `BaseAdapter` ABC → `OpenAICompatAdapter` proxies requests to upstream `/chat/completions` and `/embeddings` endpoints, normalizes response into Pydantic models.
- **Content filter**: Regex matching against `BLOCKED_PATTERNS` (harm/violence/weapons/child abuse) and `SENSITIVE_TOPICS` (self-harm/suicide/hate speech) — returns flags for audit logging.
- **Rate limiting**: In-memory `TokenBucket` per process (not distributed). Needs Redis integration for multi-worker deployments.
- **DB migrations**: Async Alembic env, auto-generates from `Base.metadata`. Run `alembic revision --autogenerate` after model changes.

### Test structure

Tests use SQLite in-memory databases via `aiosqlite`. The `conftest.py` provides `db_session` and `test_user` fixtures that create/drop tables per test run. Organized by module: `test_api/`, `test_services/`, `test_middleware/`, `test_adapters/`, `test_scanner/`.

### Config (.env)

Key vars: `DATABASE_URL`, `REDIS_URL`, `SECRET_KEY`, `JWT_ALGORITHM`, `DEFAULT_DAILY_QUOTA`, `RATE_LIMIT_RPM`, `CONTENT_FILTER_ENABLED`. See `.env.example`.

## Design constraints (from freeAPI-design.md)

- Self-hosted open-source models first (Llama, Mistral, etc.)
- Multi-layer abuse prevention (content filter, rate limiting, quotas, reputation)
- Privacy: encrypt PII, support data deletion
- License compliance: respect each model's license terms
- No API key scraping/reselling
