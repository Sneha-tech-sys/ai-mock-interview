# Talking about this project in interviews

Realistic questions an interviewer will ask about this project, with answers based on the
actual code. Learn the *reasoning*, not the words: interviewers dig one level deeper
than whatever you say.

---

## Resume bullets

Pick 3-4. Replace the `[ ]` placeholders with numbers you have measured. Never invent metrics.

- Built an **AI mock-interview platform** (FastAPI, PostgreSQL + pgvector, Redis, React) that
  generates non-repeating questions with **RAG and embedding de-duplication** and grades
  spoken or typed answers against a rubric with an LLM.
- Designed **rubric-based scoring** (score computed from per-point coverage, not the model's
  raw number), which made grades consistent between runs; reduced score variance by `[ ]`.
- Implemented **secure auth**: short-lived JWT access tokens held in memory, httpOnly refresh
  cookies with **rotation and reuse detection** (a stolen token revokes all sessions), and
  per-account and per-IP brute-force throttling.
- Built **privacy-first browser proctoring** (face detection with MediaPipe/WASM, voice
  activity detection, focus/full-screen/paste tracking) that analyses video **on device**, uploads
  only event metadata, and works offline with a local event queue.
- Built **job-description matching**: LLM skill extraction plus deterministic, alias-aware gap
  analysis against the resume (handling either/or requirements), feeding a targeted mock
  interview that tests missing skills first.
- Added **spaced-repetition review** (interval doubling on strong answers) and practice streaks
  to bring weak topics back before they're forgotten.
- Found and fixed a **connection-pool exhaustion** issue (DB connections held during 5-30 s
  LLM calls), raising concurrent grading capacity from about 30 per worker to `[ ]`.
- Closed a **cost-abuse hole** where unlimited free AI calls were possible inside a mock
  session, using atomic Redis counters with refunds on provider failure.

---

## 1. "Tell me about this project." (60-90 seconds)

> It's a mock-interview platform. You pick a category, your tech stack, or upload your
> resume, and it runs a timed interview: questions one at a time, you answer by voice or
> text, and you get a score out of 10, what you missed, your own answer rewritten
> correctly, and a report card at the end.
>
> The backend is FastAPI with async SQLAlchemy on Postgres. Questions are stored with
> embeddings in pgvector, so I can retrieve similar material for generation and reject
> near-duplicates (cosine similarity above 0.9), and a user never gets the same question twice.
> Voice answers are transcribed with Whisper and graded by an LLM against a per-question rubric.
> Redis handles quotas, locks, caching and the refresh-token allowlist.
>
> The parts I'm proudest of are the scoring design, the auth, and an optional proctored mode
> that runs face and voice detection in the browser without uploading any video.

---

## 2. Architecture and design

**Q: Why FastAPI and async?**
Most request time is spent waiting on I/O: Postgres, Redis, and LLM calls that take seconds.
With async, one process serves many waiting requests instead of blocking a thread on
each. CPU-bound work (bcrypt hashing) goes to a thread pool with `run_in_threadpool`, so it
doesn't block the event loop.

**Q: How do you make sure users don't get repeated questions?**
Two layers. First, `pick_unseen` picks a stored question the user hasn't attempted. If none is left, the system
generates one with the LLM, embeds it, and checks cosine similarity against existing questions in
pgvector. Above the 0.9 threshold it's a duplicate, so it retries, up to `MAX_GENERATION_RETRIES` times.
Embeddings are cached in Redis by text hash, so the same text is never paid for twice.

**Q: Why compute the score from the rubric instead of asking the model for a number?**
The model's single 0-10 number drifts between runs. Instead, the model marks each rubric point as covered,
partial or missing, and the code computes the score, with penalties for incorrect statements.
That makes grading consistent and explainable: the user sees exactly which points cost them.
If the model doesn't grade every rubric point, it falls back to the model's score. The
temperature is 0 for grading.

**Q: What happens if the AI returns broken JSON?**
The response is validated against a Pydantic schema. On failure, the validation errors are
sent back to the model once ("that didn't match, return corrected JSON"). If it fails again,
an `AIServiceError` reaches a global handler that returns a clean 503, and the user's
quota is refunded so they aren't charged for our failure.

**Q: How does the mock interview load questions without making the user wait?**
Questions are added lazily. While you answer question N, the frontend prefetches N+1.
The endpoint is idempotent by index: asking for an index that's already served returns the
same question. A Redis lock per session stops the prefetch and a click from both generating
question N+1.

**Q: How is the provider abstracted?**
Everything depends on an `AIProvider` interface (`chat_json`, `embed`, `transcribe`). There's
an OpenAI-compatible implementation (which also works with OpenRouter by changing the base URL)
and a fake offline provider for development and tests. The fake is refused in production unless
explicitly allowed.

---

## 3. Security

**Q: Walk me through your authentication.**
Login returns a 15-minute access JWT, which the frontend keeps **only in memory**, never in
localStorage, so an XSS can't simply read it from storage. The refresh token is an **httpOnly,
SameSite=Lax cookie scoped to `/auth`**, so it's only sent to auth endpoints. Each refresh
**rotates** it: the old token's ID is deleted from a Redis allowlist and a new one is issued.

**Q: What if a refresh token is stolen?**
That's what reuse detection is for. If a token arrives with a valid signature but its ID is no
longer in the allowlist, it has already been used, so either the attacker or the real user
is replaying it. I can't tell which, so I **revoke every session for that user**. Both
are forced to log in again, and only the real user can.

**Q: Then how do you avoid logging users out when two tabs refresh at the same time?**
That's a real race: two tabs refreshing with the same cookie would look like reuse. The
frontend de-duplicates refreshes within a tab and uses the **Web Locks API** to serialise
them across tabs.

**Q: How do you stop brute force?**
Fixed-window counters in Redis: 10 attempts per account per 15 minutes (from any IP) and 50 per
IP (across accounts). A correct password resets the account counter. Login takes the same
time whether or not the email exists (a dummy bcrypt check), so it doesn't reveal which emails
are registered.

**Q: How do you get the real client IP behind proxies, and why does it matter?**
Rate limits by IP are useless if an attacker can set `X-Forwarded-For` themselves. nginx
**overwrites** that header with the real remote address instead of appending to it, and only trusts
the IP header from the known proxy range (Cloudflare).

**Q: What other hardening is there?**
A strict CSP (scripts from self only), security headers on every response, docs hidden in
production, and the app **refusing to start in production** with unsafe config (insecure
cookies, a placeholder JWT secret, wildcard CORS). Resume contact details are stripped before storage,
and uploads are size-limited and type-checked before any quota is spent.

**Q: What would you add next?**
Email verification, password reset, TOTP 2FA, sandboxed document parsing, an audit log, and
prompt-injection defences, since resume and answer text are user-controlled and reach the LLM.

---

## 4. Proctoring (expect many questions here)

**Q: How does the proctoring work?**
All in the browser. MediaPipe's BlazeFace model, compiled to WebAssembly, runs on the
camera feed every 400 ms to count faces and estimate head turn from the eye and nose keypoints.
A Web Audio analyser measures speech-band energy against an adaptive noise floor to catch voices
while the candidate *isn't* recording. Browser events cover tab switches, focus loss, leaving
full screen, paste, and devtools shortcuts. Optionally the candidate must share their entire
screen, and I verify `displaySurface === "monitor"`.

**Q: How do you avoid false positives?**
Every continuous signal is debounced: no face must last 2.5 s, looking away 3 s, and voice
1.5 s. Focus losses under 1 s are ignored. On the server, each event type has a weight and a
**cap**, so one noisy detector can't destroy the score. The report says signals can have innocent
causes, and the result is "review", not "fail".

**Q: Why not just record the video and analyse it on the server?**
Privacy, cost and bandwidth. Uploading continuous video from every candidate is expensive
and sensitive data I'd then have to protect. On-device analysis means only metadata leaves
the browser.

**Q: Can it be cheated?**
Yes, and I say that openly. Anything in the browser can be bypassed by someone determined: a
second phone, or a modified browser. It's a deterrent and a review aid. For high-stakes hiring
you'd add a live human interviewer or server-side recording.

**Q: What if the candidate loses internet mid-interview?**
Events go into a queue in localStorage and are removed only after the server confirms them. On
reconnect, or on the next page load, the queue flushes. Before the report is built, the frontend
flushes explicitly, so the integrity section is complete.

**Q: How do you stop someone spamming the events endpoint?**
50 events per batch, 30 batches per minute per session, and a 500-event cap per session tracked with
a Redis counter. Event types are an enum validated by Pydantic. Only the session owner, while the
interview is in progress, can post.

---

## 4b. Job match and spaced repetition

**Q: How do you calculate the match between a job and a resume? Why not ask the LLM?**
The LLM only extracts structured skills from the posting, validated against a schema. The match itself is
plain code: normalise names (aliases like Postgres to PostgreSQL, versions), then compare.
Required skills weigh double. If you ask an LLM "how well do I match?", you get a different number every call
and can't explain it. My number is repeatable, and every point can be traced to a skill.

**Q: What edge cases did real postings show you?**
"PostgreSQL **or** MySQL". The model listed both as required, so a PostgreSQL user was
penalised for MySQL. I told the prompt to keep alternatives together ("PostgreSQL / MySQL")
and made the matcher accept any one of them, while "CI/CD" stays a single skill. Also false
matches: substring matching would say "Java" is in "JavaScript" and "React" is in "React Native", so
I only allow a version or generic suffix ("PostgreSQL 16", "CI/CD pipelines").

**Q: How does the interview plan use the gap analysis?**
It reuses stack mode with an ordered plan: missing required skills first (that's the real
risk in the interview), then the claimed skills (they'll be probed), then a behavioural round.
Difficulty comes from seniority.

**Q: Explain your spaced-repetition logic.**
For each topic, from the attempt history: the base interval comes from the average of the last 3 scores (1, 2, 4
or 7 days), and doubles for each consecutive score of 7+, capped at 60 days. Due topics sort weakest first.
It's a pure function over existing data (no new table), so it's trivially testable and can't
drift out of sync with attempts.

---

## 5. Scaling and the bugs I found (great stories, tell them)

**Q: Tell me about a bug you found.**
> Answers are graded with an LLM call that takes 5-30 seconds. I noticed the request read the
> question from Postgres first, which opens a transaction, and kept it open during the AI
> call. With a pool of 10 plus 20 overflow, about 30 people grading at the same time would
> hold every connection, and everyone else would queue and time out, even though the
> database itself was idle. The fix was to commit the read transaction before the AI call.
> With `expire_on_commit=False` the loaded objects stay usable. I added a test that
> asserts the commit happens before the AI call.

**Q: Another one?**
> Answers inside a mock interview deliberately don't use the daily answer quota, but there
> was no cap per question. Someone could start one mock and post answers to the same question
> in a loop: unlimited Whisper and GPT calls at my expense. I added an atomic Redis counter
> per session and question (max 3), refunded when the AI call fails, so users aren't
> punished for outages.

**Q: How would you scale this to 10,000 concurrent users?**
1. Several workers and replicas, with **PgBouncer** in front of Postgres. Do the connection
   math, because replicas × pool size easily exceeds `max_connections`.
2. **Move AI work to a job queue** (arq or Celery). The answer endpoint returns 202 with a
   job ID, workers do transcription and grading, and the client gets the result via SSE or polling.
   That absorbs provider rate limits instead of failing requests.
3. Separate Redis for cache and auth (with `allkeys-lru`, a refresh token could be evicted and
   trigger the reuse detector, logging the user out everywhere).
4. An HNSW index on pgvector, partitioned attempt tables, a read replica for analytics, and
   object storage for audio with pre-signed uploads.
5. Load testing with k6 before launch, plus metrics on AI latency, queue length and pool usage.

**Q: How do you handle the AI provider being slow or down?**
Client timeouts, SDK retries, a clean 503 to the user, and quota refunds. Next steps: a second
fallback model, a circuit breaker so a dead provider fails fast, and the job queue so
outages delay results instead of losing them.

---

## 6. Testing and process

**Q: How did you test it?**
Check scripts per area (auth, attempts, mock, RAG, resume, admin, proctoring) that run with no
services: an in-memory fake Redis (`fakeredis`), stubbed AI and web providers, and fake DB
sessions. They cover security behaviour (token reuse revokes sessions, quotas refunded on
failure, other users' sessions return 404) as well as happy paths. CI runs ruff, the checks, ESLint and
the production build. Pure functions like `build_report` and `build_integrity` are tested directly.

**Q: What would you do differently?**
Start with a job queue for AI work from day one instead of in-request calls, use pytest with
fixtures instead of standalone scripts, and add end-to-end browser tests (Playwright) for
the interview flow.

---

## 7. Quick-fire concepts they may ask about

| Topic | One-line answer you should be able to expand |
|---|---|
| RAG | Retrieve relevant stored material by embedding similarity, add it to the prompt, and generate grounded output |
| pgvector | Postgres extension for vector columns and similarity search (`<=>` cosine distance), with IVFFlat or HNSW indexes |
| JWT vs sessions | JWTs are stateless and verified by signature; revocation needs state (hence the refresh allowlist) |
| CSP | Header limiting where scripts and resources load from, the main mitigation for XSS impact |
| CORS | The browser's rule for cross-origin reads; `allow_credentials` needs explicit origins, never `*` |
| Idempotency | The same request twice has the same effect once (`/mock/{id}/next` by index) |
| Distributed lock | Redis `SET NX` with a timeout; here it prevents two requests creating the same question |
| Rate limiting | Fixed window here; sliding window or token bucket are smoother alternatives |
| WebRTC / SFU | Peer media; an SFU forwards streams for multi-party calls and recording |
| WASM | Compiled code running in the browser at near-native speed (MediaPipe face detection) |
