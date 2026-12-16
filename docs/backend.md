# Backend

FastAPI on Python 3.11, async from top to bottom: async routes, async SQLAlchemy over
asyncpg, async Redis, and async OpenAI and HTTP clients. One slow AI call doesn't block
other users.

- [Python 3.11](#python-311)
- [FastAPI](#fastapi)
- [Uvicorn](#uvicorn)
- [Pydantic v2 and pydantic-settings](#pydantic-v2-and-pydantic-settings)
- [SQLAlchemy 2 (async) and asyncpg](#sqlalchemy-2-async-and-asyncpg)
- [Alembic](#alembic)
- [Auth: PyJWT and bcrypt](#auth-pyjwt-and-bcrypt)
- [Rate limits and quotas](#rate-limits-and-quotas)
- [Ruff](#ruff)
- [Tests](#tests)
- [Recipes](#recipes)

---

## Python 3.11

**Why:** good async support, `X | None` type syntax, and the version the Docker image
(`python:3.11-slim`) and CI use. Newer versions work locally too.

```powershell
cd backend
python -m venv .venv
.venv\Scripts\activate            # macOS/Linux: source .venv/bin/activate
pip install -r requirements-dev.txt   # app + test/lint tools
```

`requirements.txt` holds what production needs. `requirements-dev.txt` adds aiosqlite,
fakeredis, lupa and ruff for tests and lint.

Docs: https://docs.python.org/3.11/

---

## FastAPI

**What:** a web framework that builds request validation, serialization and OpenAPI
docs from type hints.

**Where:** [`app/main.py`](../backend/app/main.py) creates the app, adds CORS and the
security-headers middleware, and includes the routers in
[`app/routers/`](../backend/app/routers/):

| Router | Prefix | Purpose |
|---|---|---|
| `auth.py` | `/auth` | signup, login, refresh, logout, me |
| `categories.py` | `/categories` | listed categories with topics |
| `questions.py` | `/questions` | next unseen question, generate, list, get |
| `attempts.py` | `/attempts` | submit answer (text or audio), history, analytics |
| `mock.py` | `/mock` | start (category / stack / resume), next, answer, finish |
| `resume.py` | `/resume` | upload, profile, delete, resume question |
| `notes.py` | `/notes` | study notes |
| `admin.py` | `/admin` | ingest documents/question banks, collect from web, hide questions |

**Patterns used here**

- **Dependencies** ([`app/core/deps.py`](../backend/app/core/deps.py)) are injected
  with `Annotated` aliases: `DbSession`, `RedisDep`, `CurrentUser`, `AdminUser`. A route
  that needs a logged-in user just takes `user: CurrentUser`.
- **Schemas** in `app/schemas/` set `response_model`, so the reference answer and rubric
  are never sent to the browser by accident.
- **Slow CPU work** (bcrypt, PDF parsing) runs in `run_in_threadpool` so it doesn't
  block the event loop.
- **Errors** are `HTTPException` with a plain-English `detail`, which the frontend shows
  as-is.

**API docs:** with `ENV=development`, open http://localhost:8000/docs (Swagger UI). They
are switched off in production.

Docs: https://fastapi.tiangolo.com/

---

## Uvicorn

**What:** the ASGI server that runs FastAPI.

```powershell
uvicorn app.main:app --reload              # development, auto-reload on save
```

In Docker the command is
`uvicorn app.main:app --host 0.0.0.0 --port 8000 --proxy-headers --forwarded-allow-ips='*'`.
`--proxy-headers` makes `request.client.host` the visitor's IP taken from
`X-Forwarded-For`, which the per-IP rate limits rely on. That's only safe because nginx
**overwrites** that header (see [devops.md](devops.md#nginx)), so never expose port 8000
directly.

Docs: https://www.uvicorn.org/

---

## Pydantic v2 and pydantic-settings

**What:** data validation from type hints.

**Three jobs here:**

1. **API schemas** (`app/schemas/*.py`): request bodies and responses.
2. **AI output schemas** (`app/schemas/ai.py`): `GeneratedQuestion`, `AnswerEvaluation`,
   `ResumeProfile` and others. The model is asked for JSON, which is validated against
   these. Invalid JSON is retried once, then fails cleanly (see [ai.md](ai.md)).
3. **Configuration** ([`app/core/config.py`](../backend/app/core/config.py)): `Settings`
   reads `.env` and environment variables, and `get_settings()` caches it.

**Production guard:** `Settings._safe_in_production` refuses to start when
`ENV=production` and any of these is true:
- the cookies aren't secure
- `JWT_SECRET` is a placeholder
- CORS allows `*` or localhost
- the offline AI is on without `ALLOW_OFFLINE_AI=true`

**Main settings**

| Setting | Default | Notes |
|---|---|---|
| `ENV` | development | `production` turns on the guard and hides `/docs` |
| `DATABASE_URL` | required | `postgresql+asyncpg://user:pass@host:5432/db` |
| `REDIS_URL` | redis://localhost:6379/0 | |
| `JWT_SECRET` | required (32+ chars) | `python -c "import secrets; print(secrets.token_urlsafe(48))"` |
| `COOKIE_SECURE` / `COOKIE_PATH` | false / `/auth` | `true` and `/api/auth` behind the nginx proxy |
| `CORS_ORIGINS` | http://localhost:5173 | comma-separated |
| `AI_PROVIDER` | openai | `fake` = offline |
| `OPENAI_*` | gpt-4o-mini, text-embedding-3-small, whisper-1 | |
| `TAVILY_API_KEY` | empty | web search off when empty |
| `FREE_TIER_DAILY_*` | 5 evals, 20 generations, 3 mocks, 5 resumes | per user per UTC day; admins exempt |
| `DB_POOL_SIZE` / `DB_MAX_OVERFLOW` / `DB_POOLER_MODE` | 10 / 20 / false | pooler mode for PgBouncer-style poolers |

Docs: https://docs.pydantic.dev/ · https://docs.pydantic.dev/latest/concepts/pydantic_settings/

---

## SQLAlchemy 2 (async) and asyncpg

**What:** an ORM with typed models (`Mapped[...]`), used in async mode over the asyncpg
driver.

**Where:**
- [`app/db/session.py`](../backend/app/db/session.py) holds the engine and the
  `async_sessionmaker`.
- [`app/db/options.py`](../backend/app/db/options.py) holds the asyncpg options for
  pooler mode.
- `app/models/` holds the tables (described in [database.md](database.md)).

**How it's used**

```python
from sqlalchemy import select

async def list_recent(db: DbSession, user: CurrentUser):
    rows = await db.scalars(
        select(Attempt).where(Attempt.user_id == user.id).order_by(Attempt.created_at.desc()).limit(20)
    )
    return rows.all()
```

- One session per request (the `DbSession` dependency), committed by the service that
  changes data.
- Vector search uses pgvector's comparator, for example
  `Question.embedding.cosine_distance(vec)`, so it stays in SQL.
- **Gotcha:** lazy loading doesn't work in async mode. Load relationships with
  `selectinload(...)` or query them explicitly.
- **Gotcha:** behind a transaction pooler (PgBouncer, Supabase), set
  `DB_POOLER_MODE=true`. That turns off the prepared-statement cache and gives each
  statement a unique name.

Docs: https://docs.sqlalchemy.org/en/20/orm/extensions/asyncio.html · https://magicstack.github.io/asyncpg/

---

## Alembic

**What:** schema migrations for SQLAlchemy.

**Where:** `backend/alembic/versions/`:

| Revision | Adds |
|---|---|
| 001 | pgvector extension, all base tables, default categories |
| 002 | HNSW vector indexes, lookup indexes, duplicate-question guard |
| 003 | mock session settings (question count, topic, web search) |
| 004 | stack categories, hidden `mixed`/`resume` categories, personal questions (`owner_user_id`), mock modes, `resumes` table |

```powershell
alembic upgrade head                      # apply all
alembic downgrade -1                      # undo the last one
alembic revision -m "add xyz"             # new empty migration (write it by hand)
```

The backend Docker image runs `alembic upgrade head` on start. Set
`RUN_MIGRATIONS=false` to skip that when running several replicas. CI checks every
migration on real Postgres with pgvector: **up → down to base → up**. A migration
without a working `downgrade()` fails CI.

Docs: https://alembic.sqlalchemy.org/

---

## Auth: PyJWT and bcrypt

**Where:**
- [`app/core/security.py`](../backend/app/core/security.py) creates and checks tokens
  and hashes passwords.
- [`app/routers/auth.py`](../backend/app/routers/auth.py) has the endpoints.
- [`app/services/token_store.py`](../backend/app/services/token_store.py) records
  refresh tokens in Redis.

**Flow**

1. **Login/signup** returns an **access token** (JWT, 15 min) in the JSON body and sets a
   **refresh token** (JWT, 7 days) as an `httpOnly`, `SameSite=Lax` cookie scoped to
   `COOKIE_PATH`.
2. The frontend keeps the access token **in memory only** and sends
   `Authorization: Bearer …`.
3. `POST /auth/refresh` **rotates** the refresh token: it issues a new one and burns the
   old one. If a burned token comes back, that's treated as theft and **every** session
   of that user is revoked.
4. Refresh tries every `refresh_token` cookie the browser sends, so a stale cookie (old
   path or old secret) can't shadow the valid one.

**Why PyJWT + bcrypt directly** (and not python-jose/passlib): both are maintained,
small, and do exactly what's needed. Password checks run in a thread pool and always
spend bcrypt time, even for unknown emails, so response timing doesn't reveal which
emails exist.

**Make someone an admin:** `python -m scripts.make_admin someone@example.com`

Docs: https://pyjwt.readthedocs.io/ · https://pypi.org/project/bcrypt/

---

## Rate limits and quotas

[`app/core/rate_limit.py`](../backend/app/core/rate_limit.py), backed by Redis:

| Kind | Function | Used for |
|---|---|---|
| Daily quota (resets at UTC midnight) | `consume_daily_quota` / `refund_daily_quota` | AI-costing actions; refunded when the AI call fails |
| Sliding window | `hit_window_limit` / `clear_window_limit` | login (10 / 15 min per account, 50 per IP), signup (10 / hour per IP) |

Over the limit, the API returns `429` with a `Retry-After` header.

---

## Ruff

**What:** a fast Python linter (and formatter), configured in `backend/ruff.toml`.

```powershell
ruff check .            # what CI runs
ruff check . --fix      # auto-fix what it can
```

Docs: https://docs.astral.sh/ruff/

---

## Tests

The `backend/tests/check_*.py` scripts run against SQLite (aiosqlite) and
**fakeredis**, with the AI provider stubbed, so they need no services or keys:

| Suite | Checks |
|---|---|
| `check_auth.py` | signup/login, refresh rotation and theft detection, stale cookies, quotas, OpenAI client retries, embedding cache, security headers, brute-force limits |
| `check_rag.py` | question banks (every category has easy/medium/hard), unseen picking, dedup |
| `check_attempts.py` | answer submission, scoring, history, analytics |
| `check_mock.py` | mock sessions, prefetch, skip, report |
| `check_admin.py` | ingest and admin endpoints |
| `check_resume.py` | resume extraction, contact scrubbing, privacy of personal questions, resume mocks |

```powershell
python tests/run_all.py          # all suites, as CI does
python tests/check_resume.py     # one suite
```

---

## Recipes

**Add an endpoint**
1. Add a Pydantic schema in `app/schemas/`.
2. Put the logic in a function in `app/services/`, taking `db`, `redis` and the user as
   arguments.
3. Add the route in `app/routers/<area>.py` with `response_model=` and the dependencies
   it needs (`CurrentUser`, `DbSession`, `RedisDep`).
4. If it calls the AI, wrap it in `consume_daily_quota(...)` and refund the quota on
   `AIServiceError`.
5. Add checks to the matching `tests/check_*.py`.

**Add a column**
1. Change the model in `app/models/`.
2. Write `alembic/versions/00N_*.py` with both `upgrade()` and `downgrade()`.
3. Run `alembic upgrade head`, then `alembic downgrade -1`, then `alembic upgrade head`
   locally.

**Add a technology to "My stack"**
1. Add it to the right category in [`app/core/topics.py`](../backend/app/core/topics.py).
2. Optionally add questions to `data/question_bank/<category>.json` and run
   `python -m scripts.seed_rag`.
