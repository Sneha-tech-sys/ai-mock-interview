# Database and cache

- [PostgreSQL 16](#postgresql-16)
- [pgvector](#pgvector)
- [Schema](#schema)
- [Redis](#redis)
- [Backups](#backups)

---

## PostgreSQL 16

**Why Postgres:** relational data (users → attempts → questions), JSONB for flexible
feedback and reports, and pgvector for similarity search in the same database. RAG
needs no separate vector store.

**Image:** `pgvector/pgvector:pg16`, which is Postgres 16 with the extension
pre-installed.

```powershell
docker compose up -d postgres redis      # local dev: Postgres on 5432, Redis on 6379
```

Connect with psql:

```powershell
docker compose exec postgres psql -U interview -d interview_db
```

**Connection string format:** `postgresql+asyncpg://USER:PASSWORD@HOST:5432/DB`. The
`+asyncpg` part tells SQLAlchemy which driver to use.

Docs: https://www.postgresql.org/docs/16/

---

## pgvector

**What:** a Postgres extension that adds a `vector(n)` column type, distance operators
and approximate nearest-neighbour indexes.

**Used for**
- **Deduplication:** a newly generated question is rejected if its cosine similarity to
  an existing question in the category is at least `DEDUP_SIMILARITY_THRESHOLD` (0.9).
- **RAG context:** the note and document chunks closest to a topic are passed to the
  model when it writes a question.
- **Avoiding repeats:** the model is shown the user's most similar recent questions and
  told not to ask them again.

**How:** both `questions.embedding` and `documents.embedding` are `vector(1536)`, the
size of OpenAI `text-embedding-3-small`. Both have **HNSW** indexes with
`vector_cosine_ops` (migration 002).

```sql
-- the 5 questions nearest to a vector, by cosine distance
SELECT id, text, embedding <=> :vec AS distance
FROM questions
WHERE category_id = :cat AND owner_user_id IS NULL
ORDER BY embedding <=> :vec
LIMIT 5;
```

In Python this is `Question.embedding.cosine_distance(vec)`, from `pgvector.sqlalchemy`.

**Gotcha:** changing the embedding model or its size means changing `EMBEDDING_DIM`,
writing a migration for the column type, and re-embedding everything
(`python -m scripts.seed_rag`). The embedding cache key includes the model name, so old
vectors are never mixed in.

Docs: https://github.com/pgvector/pgvector · https://github.com/pgvector/pgvector-python

---

## Schema

| Table | Holds | Key columns |
|---|---|---|
| `users` | accounts | `email` (unique), `hashed_password`, `full_name`, `role` (user/admin), `is_active` |
| `categories` | interview areas | `slug`, `name`, `is_listed` (false for the hidden `mixed` and `resume` categories) |
| `questions` | the question pool | `category_id`, `difficulty`, `topic`, `text`, `reference_answer`, `rubric_points` (JSON), `expected_keywords`, `tags`, `follow_up_question`, `embedding`, `is_ai_generated`, `source` (where it came from, e.g. a URL), `is_active`, `owner_user_id` (set = personal resume question) |
| `documents` | RAG chunks from notes and uploaded files | `title`, `source`, `topic`, `chunk_index`, `content`, `embedding` |
| `notes` | study notes | `topic`, `title`, `content_md` |
| `attempts` | each answer | `user_id`, `question_id`, `answer_mode` (text/audio), `user_answer`, `transcript`, `score`, `communication_score`, `feedback_json` (rubric coverage, improved answer, corrections…), `duration_sec`, `mock_session_id` |
| `mock_sessions` | mock interviews (UUID id) | `category_id`, `difficulty`, `num_questions`, `topic`, `mode` (category/stack/resume), `plan_json` (stack rotation), `question_ids`, `status`, `report_json` |
| `resumes` | one per user | `user_id` (unique), `filename`, `text` (contact details removed), `profile_json` (skills, projects, level) |

**Privacy rule:** personal questions (`owner_user_id IS NOT NULL`) are filtered out of
every shared lookup, such as unseen picking, similarity search and listing. Only their
owner can fetch or answer them. Deleting a user removes their personal questions
(`ON DELETE CASCADE`).

---

## Redis

**Image:** `redis:7-alpine`, run with AOF persistence (`--appendonly yes`) and, in
production, a 128 MB `allkeys-lru` memory cap.

**Why:** fast counters with expiry (quotas, rate limits), one-time tokens and caches.
None of it is precious: losing Redis logs people out and resets today's quotas, nothing
more.

**Client:** `redis.asyncio` from [`app/core/redis.py`](../backend/app/core/redis.py),
injected as the `RedisDep` dependency.

**What's stored**

| Data | Purpose | Expiry |
|---|---|---|
| Daily quotas per user and bucket (evals, generate, mock, resume) | free-tier limits | UTC midnight |
| Login/signup windows (per account hash, per IP) | brute-force protection | 15 min / 1 hour |
| Refresh-token IDs per user | rotation and theft detection | 7 days |
| Questions served per user | "seen" tracking (shown counts, not just answered) | 90 days |
| Embedding cache (key includes the model) | avoid paying twice for the same text | 30 days |
| Web-search cache | avoid repeat Tavily calls | 1 day |
| Locks per mock session | one question generated at a time per session | seconds |

Look inside:

```powershell
docker compose exec redis redis-cli --scan --count 100 | more
```

**Tests and offline development** use **fakeredis**: an in-memory Redis for the tests,
and a TCP server for local runs without Docker. `lupa` lets it run the Lua script
behind Redis locks.

Docs: https://redis.io/docs/latest/ · https://redis.readthedocs.io/ · https://fakeredis.readthedocs.io/

---

## Backups

Production data lives in the `pgdata` Docker volume.

```bash
# dump (compressed, custom format)
docker compose -f docker-compose.prod.yml --env-file .env.prod exec -T postgres \
  pg_dump -U interview -d interview_db -Fc > backup-$(date +%F).dump

# restore into an empty database
docker compose -f docker-compose.prod.yml --env-file .env.prod exec -T postgres \
  pg_restore -U interview -d interview_db --clean --if-exists < backup-2026-01-01.dump
```

Keep copies off the server. A dump stored on the same disk doesn't protect against
losing the server.
