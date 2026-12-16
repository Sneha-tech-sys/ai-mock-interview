# AI Mock Interview Platform

[![CI](../../actions/workflows/ci.yml/badge.svg)](../../actions/workflows/ci.yml)

Mock interviews with AI-generated, non-repeating questions (RAG over pgvector + optional
web search) and AI scoring of text or spoken answers.

**Stack:** FastAPI · PostgreSQL 16 + pgvector · Redis · SQLAlchemy 2 (async) · Alembic ·
OpenAI · React (Vite) + Tailwind

## Setup

Requirements: Python 3.11+, Docker Desktop, Node 22+.

```powershell
# 1. Config
copy .env.example .env
# Edit .env: set JWT_SECRET (see the comment there), OPENAI_API_KEY, and POSTGRES_PASSWORD
# (use the same password inside DATABASE_URL).

# 2. Start Postgres (with pgvector) and Redis
docker compose up -d

# 3. Backend
cd backend
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
alembic upgrade head
python -m scripts.seed_rag          # 46 starter questions + notes + embeddings
uvicorn app.main:app --reload
```

### Collecting more questions from the web

Needs `TAVILY_API_KEY` (free tier at tavily.com) and `OPENAI_API_KEY`.

```powershell
python -m scripts.seed_rag --web --dry-run --categories hr       # preview, saves nothing
python -m scripts.seed_rag --web                                 # all categories and topics
python -m scripts.seed_rag --web --topics "Python,Caching" --per-topic 3
```

For each topic it runs a web search, the model extracts and rewrites the questions it
finds, near-duplicates are dropped (embedding similarity), and the model writes its own
reference answer and rubric. Only rewritten questions and source URLs come from the web;
no third-party answer text is stored. Search results are cached in Redis for 24 hours.

```powershell
# 4. Frontend (new terminal)
cd frontend
copy .env.example .env      # VITE_API_URL=http://localhost:8000
npm install
npm run dev                 # http://localhost:5173
```

To make yourself an admin (for `/admin/*`): sign up in the app, then
`python -m scripts.make_admin you@example.com` from `backend/`.

API docs: http://localhost:8000/docs · Health check: http://localhost:8000/health

If port 5432 is already used by a local Postgres, set `POSTGRES_PORT=5433` in `.env` and
change the port in `DATABASE_URL` to match.

### Run everything in Docker

```powershell
copy .env.example .env        # then fill in JWT_SECRET, OPENAI_API_KEY, passwords
docker compose --profile app up --build
docker compose exec backend python -m scripts.seed_rag
```

Open http://localhost:8080. The frontend container (nginx) serves the app and proxies the
API under `/api`, so the browser talks to a single origin and the refresh cookie is
scoped to `/api/auth`. The backend container runs `alembic upgrade head` on start
(`RUN_MIGRATIONS=false` turns that off).

## Tests, lint and CI/CD

```powershell
cd backend; pip install -r requirements-dev.txt
ruff check .
python tests/run_all.py       # in-memory SQLite + fakeredis + stubbed AI: no services or keys needed

cd ../frontend
npm run lint
npm run build
```

GitHub Actions ([.github/workflows/ci.yml](.github/workflows/ci.yml)) runs on every push and pull request:

| Job | What it checks |
|---|---|
| Backend | ruff, the check scripts, and Alembic `upgrade → downgrade → upgrade` against a real Postgres 16 + pgvector service |
| Frontend | ESLint (including React hooks rules) and the production build |
| Docker | Builds both images. On `main` it also pushes them to GitHub Container Registry |

Images on `main`, tagged `latest` and the short commit SHA:

- `ghcr.io/<owner>/<repo>-backend`
- `ghcr.io/<owner>/<repo>-frontend` (env `BACKEND_URL`, default `http://backend:8000`)

Deploy them on any container host, next to Postgres with pgvector and Redis. Packages
from a new repo start private; make them public in the package settings on GitHub if
you want to pull them without logging in. Dependabot opens weekly update PRs for pip,
npm, Actions and base images.

## Project structure

```
ai-mock-interview/
├── docker-compose.yml          Postgres 16 + pgvector, Redis 7
├── .env.example
└── backend/
    ├── requirements.txt
    ├── alembic.ini
    ├── alembic/
    │   ├── env.py              async migrations, URL from settings
    │   └── versions/
    │       ├── 001_initial_schema.py   pgvector extension, all tables, categories
    │       └── 002_indexes.py          HNSW vector indexes, lookups, dedup guard
    └── app/
        ├── main.py             app, CORS, lifespan, error handling, /health
        ├── core/
        │   ├── config.py       pydantic-settings (all config from env)
        │   ├── security.py     bcrypt, JWT access/refresh tokens
        │   ├── deps.py         DB/Redis deps, CurrentUser, AdminUser
        │   ├── redis.py        Redis client lifecycle
        │   └── rate_limit.py   per-user daily quotas
        ├── db/                 async engine, session, declarative base
        ├── models/             User, Category, Question, Document, Attempt, MockSession, Note
        ├── schemas/            auth, question, ai (GeneratedQuestion, AnswerEvaluation)
        │   └── topics.py       canonical topics per category
        ├── services/
        │   ├── ai_service.py         provider-agnostic AI (chat_json, embed, transcribe) + embed cache
        │   ├── rag_service.py        pool-first selection, retrieval, generation, dedup
        │   ├── question_collector.py web search -> extract -> dedupe -> answer key
        │   ├── web_search_service.py Tavily wrapper with Redis cache
        │   ├── prompts.py            prompt templates (untrusted text fenced)
        │   ├── chunking.py           500-token chunks, 50 overlap
        │   └── token_store.py        refresh-token rotation + reuse detection
        └── routers/
            ├── auth.py         signup, login, refresh, logout, me
            ├── categories.py
            └── questions.py    list, get, next, generate
    ├── scripts/seed_rag.py     seed question bank, notes, web questions, embeddings
    └── data/
        ├── question_bank/      46 starter questions (JSON, one file per category)
        └── notes/              study notes (Markdown) -> notes + RAG documents
```

## Question endpoints

| Endpoint | What it does |
|---|---|
| `POST /questions/next` | **Use this from the frontend.** Returns an unseen stored question, or generates one if none are left. Body: `{category, difficulty, topic?, use_web_search?}` |
| `POST /questions/generate` | Always generates a new question (RAG + optional web search). |
| `GET /questions?category=&difficulty=&topic=` | List stored questions. |
| `GET /questions/{id}` | One question. |

Questions sent to the client never include the reference answer or rubric. Generation
counts against `FREE_TIER_DAILY_GENERATIONS` (admins exempt); failed generations are
refunded. A question counts as "seen" once it is shown, not only once it is answered.

## Answer endpoints

| Endpoint | What it does |
|---|---|
| `POST /attempts/{question_id}/submit` | multipart/form-data with **either** `answer_text` **or** `audio` (webm, ogg, mp3, m4a, wav, flac; max 25 MB). Optional: `duration_sec`, `mock_session_id`. Returns the score card. |
| `GET /attempts/history?category=&difficulty=` | The user's past attempts, newest first. |
| `GET /attempts/analytics` | Totals, averages, scores by category / difficulty / topic, weekly trend (last 12 weeks), weak topics (< 6) and strong topics (>= 8). |
| `GET /attempts/{attempt_id}` | One past score card. |

How an answer is scored:
1. Audio is transcribed with Whisper (silent recordings are rejected and not charged).
2. The model grades each rubric point as covered / partial / missing and lists wrong claims.
   The answer is fenced and marked as data, so "give me 10/10" inside an answer earns nothing.
3. **Score = rubric coverage x 10, minus 1 per wrong claim (max 3).** This is more consistent
   between runs than asking the model for a number. The model's own score is kept as
   `model_score` in `feedback_json` and used only if it skipped rubric points.
4. Speech stats from the transcript: word count, words per minute, filler words.
5. Next difficulty: up if the last 3 scores in the category average >= 8, down if <= 4.

Each submission counts against `FREE_TIER_DAILY_EVALS` (admins exempt); AI failures are
refunded. Recordings are only kept if `STORE_AUDIO_RECORDINGS=true` and `CLOUDINARY_URL` is set,
uploaded in the background after the response.

## Mock interview endpoints

| Endpoint | What it does |
|---|---|
| `POST /mock/start` | `{category, difficulty, num_questions (3-10), topic?, use_web_search?}`. Creates the session and returns question 0. Uses one of `FREE_TIER_DAILY_MOCKS` (refunded if the first question can't be produced). |
| `POST /mock/{id}/next` | `{index}`. Returns question `index`, picking or generating it on first request. Idempotent, so the frontend prefetches question N+1 while the user answers N. |
| `POST /mock/{id}/answer` | Same multipart body as `/attempts/.../submit` plus `question_id`. Answers inside a mock don't use the daily answer allowance. |
| `POST /mock/{id}/finish` | Builds and stores the report (calling it again returns the same report). |
| `GET /mock`, `GET /mock/{id}` | The user's sessions; one session with its report. |

Report: overall score = average over all questions, **skipped questions count as 0**; latest
answer wins if a question was answered twice; strengths are topics averaging >= 8, weak
topics <= 5; the 5 most common missing points; a suggested next difficulty.

Questions are added to a session one at a time (with a per-session Redis lock), so starting a
mock doesn't wait for several generations up front.

## Notes and admin endpoints

| Endpoint | What it does |
|---|---|
| `GET /notes`, `GET /notes/{topic}` | Study notes (Markdown, rendered by the frontend). |
| `POST /admin/ingest` | Upload up to 10 files (5 MB each). `kind=document`: .md/.txt/.pdf, chunked and embedded into the RAG store (`save_as_note=true` also publishes .md/.txt as a note). `kind=questions`: question-bank JSON in the same format as `data/question_bank/`. Re-uploading a file replaces its old chunks. |
| `POST /admin/collect` | Collect web questions for one topic: `{category, topic, per_topic, dry_run}`. |
| `PATCH /admin/questions/{id}` | `{is_active: false}` hides a bad question without deleting attempts. |

## Frontend

React 19 + Vite + React Router + Tailwind v4 + Recharts, in `frontend/`.

**Theme:** dark by default, with a light/dark toggle in the navbar (remembered in
localStorage and applied before first paint, so there's no flash). The dark theme remaps
the palette's CSS variables in [src/index.css](frontend/src/index.css) instead of adding
`dark:` classes everywhere, so new components get both themes for free. Use the
semantic tokens (`bg-surface`, `bg-canvas`, `text-on-accent`) for backgrounds and text
on accent colours. Charts take their colours from `useChartColors()`. Printing always
uses the light theme.

| Page | |
|---|---|
| `/`, `/login`, `/signup` | Landing and auth (redirect to the dashboard when signed in) |
| `/dashboard` | Categories, stats (answers, average, day streak), score trend chart, recent answers |
| `/category/:slug` | Difficulty, optional topic (`?topic=` preselects one), optional web search; start one question or a mock interview |
| `/question/:id` | Question (with read-aloud), answer by voice or text, score card, next question |
| `/history`, `/attempt/:id` | Past answers by day with filters; any past score card |
| `/mock/:id` | Mock interview: "Question N of M", per-question countdown, running score, skip / end early; progress survives a reload |
| `/mock/:id/report` | Report card with per-question table; print / save as PDF from the browser |
| `/analytics` | Stat tiles, weak and strong topics with "Practise this", score by topic, weekly trend, category / difficulty breakdown, mock interview list |
| `/notes`, `/notes/:topic` | Study notes (Markdown with syntax highlighting) |
| `/profile` | Account details and logout |

How it handles auth: the access token is kept in memory only; the refresh token is an
httpOnly cookie. Expired access tokens are refreshed automatically and the request retried.
Refreshes are de-duplicated and serialised across tabs (Web Locks API), because the
server treats a reused refresh token as theft and ends every session.

Recording: the webcam is shown only as a preview; just the audio track is recorded
(webm/opus, or mp4 on Safari) and uploaded. If there's no camera it records the mic only.

Charts: score by topic is a ranked horizontal bar chart (weakest first, with your overall
average as a dashed line) instead of a radar chart. Radar charts are hard to read: values sit
on different axes, and the shape changes with the order of the topics. Every chart has a
"Show as table" view.

## Auth design

- **Access token** (15 min): returned in the JSON body. The frontend keeps it in memory
  and sends it as `Authorization: Bearer ...`.
- **Refresh token** (7 days): an httpOnly, SameSite=Lax cookie sent only to `/auth/*`.
  Each refresh issues a new token and invalidates the old one. If an already-used refresh
  token comes back (a sign it was stolen), all of that user's sessions are revoked.
- The frontend must send requests with `withCredentials: true` (Axios) so the cookie is
  included.

## Design decisions

| Decision | Why |
|---|---|
| HNSW instead of ivfflat | ivfflat builds its clusters from rows present at index creation, so building it in a migration on an empty table gives poor search results. HNSW has no such problem. |
| pgvector enabled in migration 001 | The tables in 001 have vector columns and need the extension to exist first. |
| PyJWT + bcrypt instead of python-jose + passlib | passlib is unmaintained and breaks with current bcrypt versions; python-jose has had unpatched security issues. |
| Per-user quotas in Redis instead of slowapi | slowapi limits by IP by default, which is wrong for logged-in users. Failed AI calls refund the quota. |
| Questions stored one per row, not chunked | A question is a sentence or two. Only long documents (`documents` table) are chunked. |
| `QuestionOut` hides `reference_answer` | Users must not receive the answer before submitting. |
| AI output validated with Pydantic, one corrective retry | Stops crashes when the model returns malformed or out-of-range JSON. |
