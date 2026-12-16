import asyncio, os, sys, uuid
os.environ.update(DATABASE_URL="postgresql+asyncpg://u:p@localhost/db",
                  JWT_SECRET="test-secret-test-secret-test-secret-123", OPENAI_API_KEY="sk-test")
sys.path.insert(0, os.getcwd())
from types import SimpleNamespace as NS

import fakeredis
from fastapi import BackgroundTasks, HTTPException
from fastapi.testclient import TestClient


def check(name, cond, extra=""):
    print(("PASS " if cond else "FAIL ") + name + (f"  [{extra}]" if not cond else ""))
    if not cond: sys.exit(1)


from app.schemas.proctoring import ProctorBatch
from app.services import proctoring_service as ps
from app.services.proctoring_service import MAX_EVENTS_PER_SESSION, build_integrity

# ---- scoring (pure)
clean = build_integrity({})
check("no events -> 100 / clean", clean.score == 100 and clean.level == "clean" and clean.flags == [])
one_blur = build_integrity({"window_blur": (1, 3000)})
check("one focus loss stays clean", one_blur.level == "clean" and one_blur.score == 96 and one_blur.time_away_sec == 3)
noisy = build_integrity({"looking_away": (200, 0)})
check("repeats capped per type (one noisy detector can't sink the score)", noisy.score == 100 - 3 * 5, noisy.score)
bad = build_integrity({"multiple_faces": (3, 0), "tab_hidden": (4, 60_000), "paste": (2, 0)})
check("strong signals -> flagged", bad.level == "flagged" and bad.score == 100 - 45 - 32 - 16, bad.score)
check("flags sorted by penalty", [f.type for f in bad.flags] == ["multiple_faces", "tab_hidden", "paste"])
check("time away from tab_hidden + window_blur", bad.time_away_sec == 60)
mid = build_integrity({"tab_hidden": (2, 0), "window_blur": (2, 0)})
check("middle band -> review", mid.level == "review" and mid.score == 76, mid.score)

# ---- storing events: cap per session
fr = fakeredis.FakeAsyncRedis(decode_responses=True)


class FakeDB:
    def __init__(self): self.added = []; self.commits = 0
    def add(self, o): self.added.append(o)
    async def commit(self): self.commits += 1


sid = uuid.uuid4()
batch = lambda n: ProctorBatch(events=[{"type": "window_blur", "question_index": 0, "duration_ms": 10}] * n)
db = FakeDB()
total = 0
for _ in range(10):
    total += asyncio.run(ps.record_events(db, fr, sid, 7, batch(50))).accepted
r = asyncio.run(ps.record_events(db, fr, sid, 7, batch(5)))
check("events capped per session", total == MAX_EVENTS_PER_SESSION and r.accepted == 0 and r.dropped == 5, (total, r))
check("only accepted events stored", len(db.added) == MAX_EVENTS_PER_SESSION and db.added[0].user_id == 7)
other = asyncio.run(ps.record_events(FakeDB(), fr, uuid.uuid4(), 7, batch(3)))
check("cap is per session", other.accepted == 3)

hot = uuid.uuid4()
try:
    for _ in range(ps.BATCHES_PER_MINUTE + 1):
        asyncio.run(ps.record_events(FakeDB(), fr, hot, 7, batch(1)))
    check("batch rate limit -> 429", False)
except HTTPException as exc:
    check("batch rate limit -> 429", exc.status_code == 429)


def state_err(session):
    try:
        ps.require_proctored_in_progress(session)
        return None
    except HTTPException as exc:
        return exc.status_code


check("non-proctored session refuses events", state_err(NS(proctored=False, status="in_progress")) == 409)
check("finished session refuses events", state_err(NS(proctored=True, status="finished")) == 409)
check("proctored + in progress accepts", state_err(NS(proctored=True, status="in_progress")) is None)

# ---- endpoint wiring
from app import main
from app.core.deps import get_current_user
from app.core.redis import get_redis
from app.db.session import get_db
from app.routers import mock as mock_router


async def _noop(): pass
main.init_redis = main.close_redis = _noop
user = NS(id=7, role="user", is_active=True)
sessions = {}


class SvcStub:
    async def get_owned(self, session_id, user_id):
        s = sessions.get(session_id)
        return s if s and s.user_id == user_id else None


async def _db(): yield FakeDB()
main.app.dependency_overrides.update({
    get_redis: lambda: fr, get_current_user: lambda: user, get_db: _db,
    mock_router.get_mock_service: lambda: SvcStub(),
})
c = TestClient(main.app)
plain, proctored = uuid.uuid4(), uuid.uuid4()
sessions[plain] = NS(user_id=7, proctored=False, status="in_progress")
sessions[proctored] = NS(user_id=7, proctored=True, status="in_progress")
body = {"events": [{"type": "tab_hidden", "question_index": 1, "duration_ms": 4000}]}
check("POST proctor-events -> 202", c.post(f"/mock/{proctored}/proctor-events", json=body).status_code == 202)
check("not proctored -> 409", c.post(f"/mock/{plain}/proctor-events", json=body).status_code == 409)
check("someone else's session -> 404", c.post(f"/mock/{uuid.uuid4()}/proctor-events", json=body).status_code == 404)
check("unknown event type -> 422",
      c.post(f"/mock/{proctored}/proctor-events", json={"events": [{"type": "hack"}]}).status_code == 422)
check("empty batch -> 422", c.post(f"/mock/{proctored}/proctor-events", json={"events": []}).status_code == 422)

# ---- mock answers: capped per question (they don't use the daily eval quota)
from app.models.question import Question
from app.schemas.ai import AnswerEvaluation, RubricCheck
from app.services import attempt_service
from app.services import submission_service as ss
from datetime import datetime, timezone

calls = []


class EvalAI:
    async def chat_json(self, *a, **k):
        calls.append(1)
        return AnswerEvaluation(rubric_coverage=[RubricCheck(point="p", status="covered")], score=9, correct_answer="c",
                                simple_explanation="s", communication_score=7, confidence_level="high")


ss.get_ai_provider = lambda: EvalAI()
async def ok_session(*a): return True
async def no_recent(*a, **k): return []
attempt_service.valid_mock_session = ok_session
attempt_service.recent_scores = no_recent
qobj = Question(id=10, category_id=1, difficulty="easy", topic="OS", text="Q?", reference_answer="r",
                rubric_points=["p"], expected_keywords=[], follow_up_question=None, is_active=True)


class SubDB:
    commits = 0
    async def get(self, model, id): return qobj
    def add(self, o): o.id = 1; o.created_at = datetime.now(timezone.utc)
    async def commit(self): SubDB.commits += 1
    async def refresh(self, o): pass


msid = uuid.uuid4()
def answer():
    return asyncio.run(ss.submit_answer(db=SubDB(), redis=fr, background=BackgroundTasks(), user=user, question_id=10,
                                        answer_text="answer", audio=None, duration_sec=None, mock_session_id=msid))
for _ in range(ss.MAX_MOCK_ATTEMPTS_PER_QUESTION):
    answer()
try:
    answer()
    check("4th answer to the same mock question -> 429", False)
except HTTPException as exc:
    check("4th answer to the same mock question -> 429", exc.status_code == 429)
check("no AI call for the refused answer", len(calls) == ss.MAX_MOCK_ATTEMPTS_PER_QUESTION)
check("read transaction ended before AI call (commit before + after)", SubDB.commits == 2 * ss.MAX_MOCK_ATTEMPTS_PER_QUESTION)
admin = NS(id=8, role="admin", is_active=True)
for _ in range(ss.MAX_MOCK_ATTEMPTS_PER_QUESTION + 1):
    asyncio.run(ss.submit_answer(db=SubDB(), redis=fr, background=BackgroundTasks(), user=admin, question_id=10,
                                 answer_text="a", audio=None, duration_sec=None, mock_session_id=msid))
check("admins aren't capped", True)


class FailAI:
    async def chat_json(self, *a, **k):
        from app.services.ai_service import AIServiceError
        raise AIServiceError("down")


ss.get_ai_provider = lambda: FailAI()
fail_sid = uuid.uuid4()
for _ in range(ss.MAX_MOCK_ATTEMPTS_PER_QUESTION + 2):
    try:
        asyncio.run(ss.submit_answer(db=SubDB(), redis=fr, background=BackgroundTasks(), user=user, question_id=10,
                                     answer_text="a", audio=None, duration_sec=None, mock_session_id=fail_sid))
    except Exception:
        pass
left = int(asyncio.run(fr.get(f"mock_attempts:{fail_sid}:10")) or 0)
check("AI failures give the attempt back", left == 0, left)
print("ALL PASSED")
