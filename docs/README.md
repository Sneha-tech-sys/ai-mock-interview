# Documentation

How the AI Mock Interview platform is built: every technology in the stack, why it's
here, where it lives in the code, and how to work with it.

| Guide | Covers |
|---|---|
| [Backend](backend.md) | Python, FastAPI, Pydantic, Uvicorn, SQLAlchemy, Alembic, auth (PyJWT + bcrypt), Ruff, tests |
| [Database and cache](database.md) | PostgreSQL 16, pgvector, the schema, Redis and every key it stores |
| [AI and RAG](ai.md) | OpenAI (chat, embeddings, Whisper), Tavily web search, question generation, answer scoring, resume reading, the offline provider |
| [Frontend](frontend.md) | React 19, Vite, React Router, Tailwind CSS v4, Recharts, Axios, Markdown rendering, ESLint |
| [DevOps and deployment](devops.md) | Docker, Docker Compose, nginx, GitHub Actions, GHCR, Dependabot, Cloudflare Tunnel, running on a VPS |
| [Roadmap](ROADMAP.md) | Bugs fixed, proctored interviews, live interviews (online/offline), scaling, security, next features |
| [Interview prep](INTERVIEW_PREP.md) | Resume bullets and realistic interview questions about this project, with answers |

New to the project? Start with the main [README](../README.md) to get it running, then
read the architecture below and the guide for the part you're changing.

## Architecture

```mermaid
flowchart LR
    U[Browser / phone] -->|HTTPS| CF[Cloudflare Tunnel]
    CF --> N[nginx<br/>frontend container]
    N -->|static files| SPA[React app]
    N -->|/api/*| API[FastAPI backend]
    API --> PG[(PostgreSQL 16<br/>+ pgvector)]
    API --> R[(Redis)]
    API -->|chat, embeddings, Whisper| OAI[OpenAI API]
    API -->|web search| TV[Tavily API]
    API -.->|optional recordings| CL[Cloudinary]
```

- The **frontend container** (nginx) serves the built React app and forwards `/api/*`
  to the backend, so the browser talks to a single origin. Cookies stay first-party,
  and CORS isn't needed in production.
- The **backend** is stateless. Everything durable lives in Postgres: users, questions
  with their embeddings, attempts, mock sessions, notes, resumes. Everything short-lived
  lives in Redis: quotas, rate limits, refresh tokens, caches and locks.
- **AI calls** go through one provider interface (`app/services/ai_service.py`), so
  the app can run fully offline with `AI_PROVIDER=fake`.

## The stack at a glance

| Layer | Technology | Version (minimum) | Used for |
|---|---|---|---|
| Language | Python | 3.11 | Backend |
| Web framework | FastAPI | 0.115 | REST API, validation, OpenAPI |
| ASGI server | Uvicorn | 0.30 | Runs FastAPI |
| Validation | Pydantic v2 + pydantic-settings | 2.7 | Request/response schemas, AI output schemas, config |
| ORM | SQLAlchemy (async) + asyncpg | 2.0 | Database access |
| Migrations | Alembic | 1.13 | Schema changes |
| Database | PostgreSQL + pgvector | 16 / 0.3 | Data + vector similarity search |
| Cache | Redis | 7 | Quotas, rate limits, tokens, caches, locks |
| Auth | PyJWT + bcrypt | 2.8 / 4.1 | Access/refresh tokens, password hashing |
| AI | OpenAI Python SDK | 1.40 | Questions, grading, embeddings, speech-to-text |
| Web search | Tavily | 0.5 | Fresh questions from the web |
| Files | pypdf, zipfile (DOCX) | 4.0 | Resume and document text extraction |
| Media storage | Cloudinary (optional) | 1.40 | Keeping answer recordings |
| Language | JavaScript (ES2023), JSX | — | Frontend |
| UI library | React | 19 | Components |
| Build tool | Vite | 8 | Dev server, production build |
| Routing | React Router | 8 | Pages |
| Styling | Tailwind CSS | 4 | Design system, dark mode |
| Charts | Recharts | 3 | Analytics |
| HTTP client | Axios | 1 | API calls, token refresh |
| Markdown | react-markdown + remark-gfm + rehype-highlight | 10 | Study notes |
| Lint | Ruff (Python), ESLint (JS) | — | Code quality, run in CI |
| Containers | Docker + Docker Compose | — | Local and production stacks |
| Web server | nginx | 1.29 | Static files, `/api` proxy, security headers |
| CI/CD | GitHub Actions + GHCR + Dependabot | — | Tests, images, dependency updates |
| Hosting | Linux VPS + Cloudflare Tunnel | — | Public HTTPS without open ports |

## Repository map

```
ai-mock-interview/
├── backend/                 FastAPI app            → backend.md
│   ├── app/
│   │   ├── core/            config, auth, Redis, rate limits, topic lists
│   │   ├── db/              engine + session setup
│   │   ├── models/          SQLAlchemy tables      → database.md
│   │   ├── schemas/         Pydantic request/response/AI schemas
│   │   ├── routers/         HTTP endpoints
│   │   └── services/        business logic, AI, RAG → ai.md
│   ├── alembic/versions/    migrations 001-004
│   ├── data/                question banks (JSON) and notes (Markdown)
│   ├── scripts/             seed_rag.py, make_admin.py
│   └── tests/               check_*.py suites + run_all.py
├── frontend/                React app              → frontend.md
│   ├── src/{pages,components,context,hooks,api,utils}
│   ├── nginx.conf.template  + security-headers.conf
│   └── public/              favicon, manifest, theme-init.js
├── docs/                    you are here
├── docker-compose.yml       local Postgres + Redis (+ full app with --profile app)
├── docker-compose.prod.yml  production stack       → devops.md
└── .github/                 CI workflow + Dependabot
```
