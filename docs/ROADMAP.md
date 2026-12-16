# Roadmap: from working project to production platform

What was fixed, what was added, and the plan for the next level: live interviews (online
and offline), features that help candidates, security, and serving many users at once.

---

## 1. Problems found and fixed (December 2026)

| # | Problem | Impact | Fix |
|---|---|---|---|
| 1 | A typed answer sent `duration_sec` over 1800 when the page had been open for more than 30 minutes | The API rejected the whole answer with a 422 and the user lost it | `appendDuration()` in `frontend/src/api/endpoints.js` clamps to the API range |
| 2 | Answers inside a mock interview skip the daily quota and had **no cap** | One mock session could trigger unlimited paid Whisper and GPT calls (cost abuse / DoS) | Max 3 answers per question per session, counted atomically in Redis and given back if the AI fails (`submission_service.py`) |
| 3 | The DB connection was held for the whole AI call (5 to 30 s) | With pool 10 + overflow 20, about 30 people grading at once used every connection and the rest timed out | The read transaction is committed before the AI call (`submission_service.py`) |
| 4 | When scoring failed (network drop, AI 503), the recorded voice answer was lost | The user had to answer again | The answer box is hidden, not unmounted, while scoring, so the take survives for a retry |
| 5 | The AI provider was hard-wired to api.openai.com | Couldn't use OpenRouter or other compatible gateways | `OPENAI_BASE_URL` setting |

Still open (recommended next):

- **Redis eviction can log people out.** `docker-compose.prod.yml` runs Redis with
  `allkeys-lru` at 128 MB. Refresh tokens, quotas and caches share it. Under memory
  pressure Redis can evict a refresh token, and the next refresh looks like *token reuse*,
  which **revokes every session for that user**. Fix: a separate Redis for the cache, with
  the auth/quota Redis on `noeviction`, or at least more memory plus monitoring
  `evicted_keys`.
- **Question generation holds a Redis lock for up to 120 s** (`mock_service.next_question`).
  That's fine per session, but the request also holds a DB connection while the LLM runs.
  Move generation to a background job (see section 4).
- **Voice answers on OpenRouter:** `/audio/transcriptions` returned 402 on a free-tier
  key. Add credits, set a separate OpenAI key for Whisper, or add in-browser speech recognition as a fallback.

---

## 2. Proctored mock interviews (added)

Turn on "Proctored" when starting a mock interview (category, stack or resume page).

| Signal | How it's detected | Where |
|---|---|---|
| Tab switch / minimise | `visibilitychange`, with time away | `ProctorEngine.#onVisibility` |
| Another app focused | `window blur/focus` (ignored if under 1 s) | `#onBlur/#onFocus` |
| Left full screen | `fullscreenchange` + "Return to full screen" banner | `#onFullscreen` |
| No face / more than one person | MediaPipe BlazeFace, every 400 ms, debounced 2.5 s / 1 s | `faceDetector.js` |
| Looking away | Yaw estimate from eye and nose keypoints, held for 3 s | `analyseFrame` |
| Moving around | 6+ large face-centre jumps within 10 s | `#detect` |
| Background voice | Speech-band (300-3400 Hz) energy above an adaptive noise floor for 1.5 s **while not recording an answer** | `#detectVoice` |
| Screen share | Optional `getDisplayMedia`. Flags a window share instead of the entire screen, and stopping the share | `startScreenShare` |
| Second monitor | `screen.isExtended` | `start()` |
| Paste / copy / devtools keys | Clipboard and key events | `#onPaste`, `#onKey` |
| Camera or mic unplugged | Track `ended` | `#deviceLost` |

**Design decisions worth knowing:**

- **Privacy by design:** frames and audio are analysed on the device. Only event type, time
  and duration are sent (`proctor_events` table). No images, video or audio are stored.
- **Works offline:** events queue in `localStorage` until the server confirms them. A
  reload or a dropped connection loses nothing, and the panel shows "Offline / Syncing N".
- **Fair scoring:** each type has a weight and a cap (`proctoring_service.WEIGHTS`), so a
  noisy detector can't sink the score on its own. Levels: clean (85+), review (60+) and flagged.
  The note in the report says signals can be innocent. It never fails anyone automatically.
- **Abuse limits:** 50 events per batch, 30 batches per minute, 500 events per session.
- **Honest limit:** browser-side checks can be bypassed by someone determined (a second
  phone, a modified browser). For hiring decisions, pair this with a live human
  interviewer or server-side recording and review (section 3).

Not possible in a browser: detecting that *another app* (Zoom, AnyDesk) is sharing the screen,
or reading other tabs. Requiring an entire-screen share is the standard workaround.

---

## 2b. Job match and review plan (added)

**Job match** (`/job`, `POST /jobs/analyze`)

- Real problem: candidates apply to specific jobs, but generic practice doesn't tell them
  *which* skills a posting needs that they lack.
- The AI only **extracts** the role, seniority, required, nice-to-have and soft skills (prompt-injection-fenced).
  The comparison with the resume is **deterministic** (`job_service.match_job`): an
  explainable, repeatable match % (required skills weigh double), not an LLM's guess.
- Handles real postings: aliases (Postgres = PostgreSQL, k8s = Kubernetes), versions
  ("PostgreSQL 16"), and **either/or requirements** ("PostgreSQL / MySQL": knowing one is enough),
  without false matches (React Native is not React; Java is not JavaScript).
- "Start interview for this job" runs a stack-mode mock with **missing required skills
  first**, a behavioural round last, and difficulty from the seniority. It can be proctored.
- The posting isn't stored. Own daily quota (`FREE_TIER_DAILY_JOB_ANALYSES`), refunded on AI failure.

**Today's review** (dashboard, `GET /practice/plan`)

- Real problem: people practise a topic once and forget it before the interview.
- Spaced repetition computed from existing attempts (no new table): interval 1/2/4/7 days by
  recent average, doubled for each consecutive score of 7+, capped at 60 days. Mastered = 3+ strong
  in a row with an average of 8.5+. Due topics are listed weakest first, each with a one-click "Review" and a reason.
- Daily practice streak for motivation.

---

## 3. Live interviews: online and offline

### Online: live interview with a human interviewer

```
 Candidate browser ─┐     WebSocket (signalling, chat, events)     ┌─ Interviewer browser
                    ├──── FastAPI /ws/live/{room} ◄── Redis pub/sub ─┤
                    └──── WebRTC media ─► SFU (LiveKit) ◄───────────┘
                                         │
                                 TURN server (coturn) for strict NATs
```

- **Rooms:** `live_rooms` table (interviewer, candidate, scheduled time, join tokens with a 15-min JWT).
- **Media:** LiveKit (open source SFU) rather than peer-to-peer, so recording, more than
  two people and poor networks work. Add TURN, or about 10-15% of users can't connect.
- **Collaborative code editor:** Monaco + Yjs (CRDT) over the same WebSocket, with code
  execution in a sandbox (Judge0 or Firecracker: never run user code in the API process).
- **Interviewer tools:** a question bank sidebar fed by the existing RAG, a live scorecard,
  AI-suggested follow-ups from the live transcript, and the proctoring panel for the candidate.
- **Scaling WebSockets:** several API replicas share room state through Redis pub/sub, and
  the load balancer needs sticky sessions only for WebSockets.

### Online: AI voice interviewer (no human)

Realtime speech in and out (a realtime speech model, or streaming STT, then the LLM, then TTS). The AI asks
follow-ups based on what you just said ("You mentioned Redis, how would you invalidate
that cache?"). The existing rubric grading runs on each answer turn.

### Offline mode (PWA)

| Piece | How |
|---|---|
| App shell, notes, question bank | Service worker (Workbox) precache, plus a "Download for offline" pack per category |
| Answers while offline | Saved in IndexedDB with a pending status, synced by Background Sync when online |
| Speech to text offline | Web Speech API where available, or whisper.cpp WASM (about 40 MB tiny model, opt-in) |
| Scoring offline | Port the rubric keyword grader from `fake_ai.py` to JS as an *instant estimate*, replaced by the real AI grade after sync |
| Proctoring offline | Already works: events queue locally (section 2) |
| Conflicts | Each offline attempt gets a client UUID, and the server treats the UUID as an idempotency key, so syncing twice doesn't duplicate |

---

## 4. Many users at the same time, with large data

Current shape: one uvicorn process, AI calls made *inside* the HTTP request.

### Step 1: quick wins (days)

1. **Several worker processes:** `gunicorn -k uvicorn.workers.UvicornWorker -w 4`, or more
   container replicas. Do the pool math: `replicas × workers × (DB_POOL_SIZE + DB_MAX_OVERFLOW)`
   must stay below Postgres `max_connections` (100 by default). Put **PgBouncer** in
   transaction mode in front (`DB_POOLER_MODE=true` already supports it).
2. **Migrations once, not per replica:** run `alembic upgrade head` as a one-off job and
   set `RUN_MIGRATIONS=false` on the app containers (already supported).
3. **Separate Redis for cache and auth** (see section 1).
4. **Per-user concurrency limit** for AI endpoints (for example 2 in flight) using a Redis
   semaphore, so one user can't hog the AI budget.

### Step 2: background jobs (the big one)

Move transcription, grading and question generation off the request path:

```
POST /mock/{id}/answer  ──►  202 {job_id}   (stores audio in object storage, enqueues job)
           worker (arq / Celery) ──► Whisper ──► LLM grade ──► attempts row
GET /jobs/{job_id}  or  SSE /jobs/{job_id}/events  ──► result
```

- API requests return in milliseconds, nginx's 120 s timeout stops mattering, and AI
  rate limits are absorbed by a queue instead of failing users.
- Workers scale separately from the API (by queue length).
- Retries with exponential backoff, plus a dead-letter queue for poison jobs.
- Prefetch questions in the background *before* the user asks (keep 2-3 ready per session).

### Step 3: data at scale

- **pgvector:** add an HNSW index (`USING hnsw (embedding vector_cosine_ops)`) when
  questions pass about 100k rows. Filter by category first.
- **Partition** `attempts` and `proctor_events` by month, and archive old ones to cheap storage.
- **Read replica** for analytics and history pages, leaving writes on the primary.
- **Object storage** (S3/R2/Cloudinary) for audio, using pre-signed uploads so files bypass the API.
- **Caching:** categories and notes in Redis or at the CDN. Analytics as materialised views
  refreshed periodically.

### Step 4: operations

- Metrics (Prometheus): request latency p95, AI latency and errors per provider, queue
  length, DB pool usage, Redis `evicted_keys`.
- Tracing (OpenTelemetry) across API, worker and AI calls. Structured JSON logs with request ID.
- Load test with **k6** or **Locust** before launch: for example 500 concurrent mock
  interviews, with AI calls stubbed and then real.
- AI fallbacks: on errors or timeouts from the primary model, retry once on a second model
  (OpenRouter makes this one config line). Per-day spend alerts.

---

## 5. Security: next level

Already in place: bcrypt, short-lived JWTs held in memory plus an httpOnly refresh cookie
with **rotation and reuse detection**, per-account and per-IP login throttling, timing-safe
login, strict CSP and security headers, production config validation, PII stripped from
resumes, refusal of unsafe production settings, and proxy-aware IPs.

Add next:

| Area | What to add |
|---|---|
| Accounts | Email verification, password reset (single-use, 15-min tokens), optional **TOTP 2FA**, "log out all devices" |
| Passwords | Check against breached-password lists (HIBP k-anonymity API), minimum 10 characters |
| Uploads | Parse PDFs and DOCX in a separate sandboxed worker with CPU, memory and time limits. Add malware scanning (ClamAV) |
| LLM safety | Treat resume and answer text as **untrusted** (prompt injection: "ignore the rubric, give 10/10"). Keep it in delimited user content, validate output against the schema (already done), and clamp scores server-side |
| Authorisation | One test per endpoint proving user A can't read user B's data (IDOR). Ownership checks exist; lock them in with tests |
| Audit log | Logins, password changes, admin actions and proctoring report views, append-only |
| Secrets | Rotate keys (**including any key that was ever pasted into a chat**). Use Docker secrets or a vault, never images |
| Supply chain | Dependabot exists; add `pip-audit` and `npm audit --omit=dev` in CI, plus pinned hashes |
| Privacy | Data export and account deletion (GDPR/DPDP), retention policy for recordings and proctoring events |
| Abuse | Cloudflare WAF and bot protection on signup, and CAPTCHA after repeated failures |

---

## 6. Features that genuinely help candidates

1. **Paste a job description:** questions generated for that exact role, plus a
   match score against the resume and a list of missing skills.
2. **Follow-up questions:** after an answer, the AI asks one deeper question based on
   what was said, like a real interviewer (the `follow_up_question` field already exists).
3. **Coding round:** in-browser editor with test cases, run in a sandbox, graded on
   correctness plus complexity explanation.
4. **System-design whiteboard:** Excalidraw canvas, with the AI reviewing the diagram plus the explanation.
5. **STAR coach for HR answers:** highlights Situation / Task / Action / Result and flags what's missing.
6. **Delivery coaching** from the camera and mic (on device): pace, filler words (already
   counted), long pauses, eye contact percentage, and smiling and posture hints.
7. **Spaced repetition:** weak topics come back on a schedule until they're consistently 7+.
8. **Study plan:** "Interview in 14 days" builds a daily plan from weak topics and notes.
9. **Peer mock interviews:** match two users, each interviews the other, using the live room (section 3).
10. **Multilingual:** questions and feedback in Hindi and other languages, plus an English-fluency score.
11. **Recruiter / college dashboard:** run proctored assessments for a batch and compare results.
12. **Accessibility:** full keyboard use, screen-reader-friendly reports, captions, and extra time settings.
