# DevOps and deployment

- [Docker](#docker)
- [Docker Compose: three ways to run](#docker-compose-three-ways-to-run)
- [nginx](#nginx)
- [GitHub Actions (CI)](#github-actions-ci)
- [GitHub Container Registry](#github-container-registry)
- [Dependabot](#dependabot)
- [Cloudflare Tunnel](#cloudflare-tunnel)
- [Deploying to a VPS](#deploying-to-a-vps)
- [Day-to-day operations](#day-to-day-operations)
- [Production checklist](#production-checklist)
- [Running without Docker](#running-without-docker)

---

## Docker

Two images, both built in CI:

| Image | Dockerfile | Contents |
|---|---|---|
| backend | [`backend/Dockerfile`](../backend/Dockerfile) | `python:3.11-slim`, dependencies, app code, migrations, scripts, `data/`. Runs as a **non-root** user (`appuser`, uid 10001). Has a `HEALTHCHECK` on `/health`. On start it runs `alembic upgrade head` (skip with `RUN_MIGRATIONS=false`), then Uvicorn. |
| frontend | [`frontend/Dockerfile`](../frontend/Dockerfile) | Two stages: `node:24-alpine` builds the app (`VITE_API_URL=/api`), then `nginx:1.29-alpine` serves `dist/`, with the config template and the security-headers snippet. |

`.dockerignore` files keep `node_modules`, `.venv`, `.env` and build output out of the
images.

Docs: https://docs.docker.com/

---

## Docker Compose: three ways to run

| File / command | Starts | For |
|---|---|---|
| `docker compose up -d` | Postgres + Redis, with ports published on localhost | local development: run the backend and frontend yourself |
| `docker compose --profile app up --build` | + backend + frontend on http://localhost:8080 | trying the whole app in containers |
| `docker compose -f docker-compose.prod.yml --env-file .env.prod up -d --build` | the production stack | a server |

**What's different in [`docker-compose.prod.yml`](../docker-compose.prod.yml)**
- **Only the frontend is published**, and only on `127.0.0.1:${APP_PORT}` (default
  4800). Postgres, Redis and the API are reachable only inside the Compose network.
- The backend gets `ENV=production`, `COOKIE_SECURE=true` and `COOKIE_PATH=/api/auth`,
  plus everything in `.env.prod`.
- Redis is capped at 128 MB (`allkeys-lru`) with AOF persistence.
- Named volumes `pgdata` and `redisdata` keep data across rebuilds.
- The Compose project name is `ai-mock-interview`, so it never collides with other
  stacks on the same server.

**`.env.prod`** (copy from [`.env.prod.example`](../.env.prod.example); it's ignored by
git):

| Variable | Notes |
|---|---|
| `APP_PORT` | local port the tunnel or proxy points at |
| `POSTGRES_PASSWORD`, `JWT_SECRET` | long random values: `python3 -c "import secrets; print(secrets.token_urlsafe(48))"` |
| `CORS_ORIGINS` | your public URL, e.g. `https://interview.example.com` |
| `AI_PROVIDER`, `OPENAI_API_KEY` | `openai` + key for real grading |
| `ALLOW_OFFLINE_AI` | `true` only to run a demo with `AI_PROVIDER=fake` |
| `TAVILY_API_KEY` | optional, for web search |

Docs: https://docs.docker.com/compose/

---

## nginx

[`frontend/nginx.conf.template`](../frontend/nginx.conf.template): the official image
runs `envsubst` on it at start, filling in `${BACKEND_URL}`, `${REAL_IP_FROM}` and
`${REAL_IP_HEADER}`.

| Location | Does |
|---|---|
| `/api/` | proxies to the backend, 120 s read timeout (AI calls), 26 MB uploads (audio) |
| `/assets/` | hashed build files, cached for a year (`immutable`) |
| `/` | the app; unknown paths fall back to `index.html`; `Cache-Control: no-cache` |

**Security headers** are in
[`frontend/security-headers.conf`](../frontend/security-headers.conf), **included in
each location**: CSP (scripts only from this site, no inline scripts), `X-Frame-Options:
DENY`, `nosniff`, `Referrer-Policy`, `Permissions-Policy` (microphone and camera on this
site only) and COOP.

> nginx gotcha: a location that has its own `add_header` **drops every server-level
> `add_header`**. That's why the headers live in a snippet that each location includes,
> not at server level. `/api/` doesn't include it: the API sends its own, stricter
> headers.

**Visitor IP behind a proxy**
- `set_real_ip_from ${REAL_IP_FROM}` + `real_ip_header ${REAL_IP_HEADER}` make
  `$remote_addr` the real visitor, but only for requests coming from the trusted proxy.
  - Default: trust nothing extra.
  - Production compose: Docker's network range with `CF-Connecting-IP`.
- nginx then **overwrites** `X-Forwarded-For` with `$remote_addr`, so a client can't
  inject a fake IP to get around the per-IP rate limits.

Docs: https://nginx.org/en/docs/ · https://hub.docker.com/_/nginx

---

## GitHub Actions (CI)

[`.github/workflows/ci.yml`](../.github/workflows/ci.yml) runs on every push and pull
request:

| Job | Steps |
|---|---|
| Backend (lint, tests, migrations) | Python 3.11 → `pip install -r requirements-dev.txt` → `ruff check` → `python tests/run_all.py` → Alembic **up / down to base / up** on a real `pgvector/pgvector:pg16` service container |
| Frontend (lint, build) | Node → `npm ci` → `npm run lint` → `npm run build` |
| Docker image (backend, frontend) | runs after both pass; builds each image with Buildx and the GitHub Actions cache; **pushes only from `main`** (pull requests just check the build) |

See runs on the repository's **Actions** tab. The README badge shows the latest result.

Docs: https://docs.github.com/actions

---

## GitHub Container Registry

Images from `main` are pushed to:

```
ghcr.io/<owner>/ai-mock-interview-backend:latest   (+ :sha-xxxxxxx)
ghcr.io/<owner>/ai-mock-interview-frontend:latest
```

Login uses the workflow's built-in `GITHUB_TOKEN` (`packages: write`), so no secret
needs setting up. New packages are **private** by default: make them public under the
package's settings, or run `docker login ghcr.io` on the server before pulling.

The server currently **builds from source** (`--build`). To deploy from images instead,
replace `build:` with `image: ghcr.io/...:sha-xxxxxxx` in the prod compose file and
run `docker compose pull && docker compose up -d`.

Docs: https://docs.github.com/packages/working-with-a-github-packages-registry/working-with-the-container-registry

---

## Dependabot

[`.github/dependabot.yml`](../.github/dependabot.yml) opens update pull requests:

| Ecosystem | Where | How often |
|---|---|---|
| pip | `/backend` | weekly |
| npm | `/frontend` | weekly |
| GitHub Actions | workflows | monthly |
| Docker base images | Dockerfiles | monthly |

CI runs on each one. Merge when it's green and you've skimmed the changelog for major
versions.

Docs: https://docs.github.com/code-security/dependabot

---

## Cloudflare Tunnel

**What:** `cloudflared` on the server makes an **outbound** connection to Cloudflare, and
Cloudflare sends your subdomain's traffic down it. You get HTTPS with a certificate,
DDoS protection, and **no open inbound ports** (only SSH needs to be reachable).

**How this app is wired**

```
https://<sub>.<domain>  →  Cloudflare  →  cloudflared (systemd service)  →  http://127.0.0.1:4800  →  nginx container
```

**Add a subdomain for an app** (on the server; back up the config first):

```bash
sudo cp /etc/cloudflared/config.yml /etc/cloudflared/config.yml.bak-$(date +%Y%m%d%H%M)
sudo nano /etc/cloudflared/config.yml
#   ingress:
#     - hostname: interview.example.com      # add this rule ABOVE the catch-all
#       service: http://127.0.0.1:4800
#     - service: http_status:404             # catch-all stays last
sudo cloudflared tunnel --config /etc/cloudflared/config.yml ingress validate
cloudflared tunnel route dns <TUNNEL_ID> interview.example.com   # creates the DNS CNAME
sudo systemctl restart cloudflared                                # other sites blip for ~2 s
```

Check which rule a URL matches:
`sudo cloudflared tunnel --config /etc/cloudflared/config.yml ingress rule https://interview.example.com`

Docs: https://developers.cloudflare.com/cloudflare-one/connections/connect-networks/

---

## Deploying to a VPS

**Needs:** Linux with Docker + Compose, about 1 GB of free RAM for the build, and either
a Cloudflare Tunnel or another reverse proxy with HTTPS.

```bash
ssh <user>@<server>
mkdir -p ~/apps && cd ~/apps
git clone https://github.com/<owner>/ai-mock-interview.git
cd ai-mock-interview

cp .env.prod.example .env.prod && chmod 600 .env.prod
nano .env.prod          # passwords, JWT secret, CORS origin, AI keys

sudo docker compose -f docker-compose.prod.yml --env-file .env.prod up -d --build
sudo docker compose -f docker-compose.prod.yml --env-file .env.prod exec backend python -m scripts.seed_rag
curl -s http://127.0.0.1:4800/api/health      # {"status":"ok"}
```

Then route a subdomain to `127.0.0.1:4800` ([above](#cloudflare-tunnel)) and create your
admin account: sign up on the site, then

```bash
sudo docker compose -f docker-compose.prod.yml --env-file .env.prod exec backend python -m scripts.make_admin you@example.com
```

---

## Day-to-day operations

Set an alias on the server to save typing:

```bash
alias dc='sudo docker compose -f ~/apps/ai-mock-interview/docker-compose.prod.yml --env-file ~/apps/ai-mock-interview/.env.prod'
```

| Task | Command |
|---|---|
| Update to latest `main` | `cd ~/apps/ai-mock-interview && git pull && dc up -d --build` |
| Only the frontend changed | `git pull && dc up -d --build frontend` |
| Status | `dc ps` |
| Logs | `dc logs -f backend` (or `frontend`, `postgres`) |
| Restart after editing `.env.prod` | `dc up -d backend` (recreates it with the new env) |
| Add questions from the web | `dc exec backend python -m scripts.seed_rag --web --categories frontend` |
| Database shell | `dc exec postgres psql -U interview -d interview_db` |
| Backup | see [database.md → Backups](database.md#backups) |
| Roll back | `git checkout <previous-commit> && dc up -d --build` (migrations: `dc exec backend alembic downgrade -1` first, if the bad release added one) |
| Stop (data kept) | `dc down` (**never** add `-v` unless you want to delete the database) |

**Switch from offline demo to real AI:** in `.env.prod` set `AI_PROVIDER=openai`,
`OPENAI_API_KEY=…` and `ALLOW_OFFLINE_AI=false`, then `dc up -d backend`. Questions
already stored keep their offline embeddings. For better duplicate detection, re-embed
with `dc exec backend python -m scripts.seed_rag`.

---

## Production checklist

- [ ] `.env.prod` has long random `POSTGRES_PASSWORD` and `JWT_SECRET`, and `chmod 600`
- [ ] `CORS_ORIGINS` is the real `https://` URL
- [ ] Only `127.0.0.1:<port>` is published, and the backend is not reachable directly
- [ ] HTTPS in front (Cloudflare Tunnel or a proxy with a certificate)
- [ ] `AI_PROVIDER=openai` with a key, or `ALLOW_OFFLINE_AI=true` on purpose for a demo
- [ ] `seed_rag` run once; an admin account created
- [ ] Regular `pg_dump` backups copied off the server
- [ ] The app refuses to start with unsafe settings (`_safe_in_production`), so if the
      backend keeps restarting, check `dc logs backend` for "Unsafe production settings"

---

## Running without Docker

For machines without Docker (how this project was developed on Windows):

| Service | Stand-in |
|---|---|
| PostgreSQL + pgvector | [PGlite](https://pglite.dev/) socket server (see below) |
| Redis | `fakeredis` TCP server: `TcpFakeServer(("127.0.0.1", 56379), server_type="redis").serve_forever()` |
| OpenAI | `AI_PROVIDER=fake` |

Start PGlite (in a folder of its own):

```powershell
npm install @electric-sql/pglite @electric-sql/pglite-socket @electric-sql/pglite-pgvector
node node_modules/@electric-sql/pglite-socket/dist/scripts/server.js --db=./data --port=55432 --extensions=@electric-sql/pglite-pgvector:vector --max-connections=1
```

Backend `.env` for that setup:

```
DATABASE_URL=postgresql+asyncpg://postgres:postgres@127.0.0.1:55432/postgres?ssl=disable
REDIS_URL=redis://127.0.0.1:56379/0
DB_POOLER_MODE=true
DB_POOL_SIZE=1
DB_MAX_OVERFLOW=0
AI_PROVIDER=fake
```

PGlite serves one connection at a time, hence the pool of 1 and pooler mode. It's fine
for development and not meant for production.
