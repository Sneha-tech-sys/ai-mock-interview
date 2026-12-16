import asyncio, os, sys, uuid
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace as NS
os.environ.update(DATABASE_URL="postgresql+asyncpg://u:p@localhost/db",
                  JWT_SECRET="test-secret-test-secret-test-secret-123", OPENAI_API_KEY="sk-test")
sys.path.insert(0, os.getcwd())
import fakeredis
from sqlalchemy.dialects import postgresql

def check(name, cond, extra=""):
    print(("PASS " if cond else "FAIL ") + name + (f"  [{extra}]" if not cond else ""))
    if not cond: sys.exit(1)

from app.models.mock_session import MockSession
from app.models.attempt import Attempt
from app.models.question import Question, Category
from app.services.mock_service import build_report, MockService, MockSessionError, verdict_for
now = datetime.now(timezone.utc)

# ---- report
def q(i, topic): return Question(id=i, text=f"Q{i}?", topic=topic)
def a(i, qid, score, mins, missing=()):
    return Attempt(id=i, question_id=qid, score=score, communication_score=6, created_at=now - timedelta(minutes=mins),
                   feedback_json={"missing_points": list(missing)})
sess = MockSession(num_questions=5, difficulty="medium", started_at=now - timedelta(minutes=20))
qs = [q(1, "OS"), q(2, "OS"), q(3, "DBMS"), q(4, "Networks"), q(5, "DBMS")]
atts = [a(10, 1, 2, 15, ["x"]), a(11, 1, 9, 14, ["x", "y"]), a(12, 2, 9, 12), a(13, 3, 4, 10, ["z", "x"]), a(14, 4, 8, 5)]
r = build_report(sess, qs, atts, now)
check("latest attempt per question wins", r.questions[0].score == 9 and r.questions[0].attempt_id == 11)
check("skipped question counts as 0 in overall", r.answered == 4 and r.overall_score == round((9 + 9 + 4 + 8) / 5, 1), r.overall_score)
check("skipped row has no attempt", r.questions[4].attempt_id is None and r.questions[4].score is None)
check("strengths / weak topics", r.strengths == ["Networks", "OS"] and r.weak_topics == ["DBMS"], (r.strengths, r.weak_topics))
check("missing points de-duplicated in order", r.top_missing_points == ["x", "y", "z"], r.top_missing_points)
check("duration from start to finish", 1190 <= r.duration_sec <= 1210)
check("verdict bands", verdict_for(8.2).startswith("Interview-ready") and verdict_for(3).startswith("Focus"))
check("next difficulty from overall (6 -> stay)", r.next_difficulty == "medium")
r2 = build_report(MockSession(num_questions=3, difficulty="easy", started_at=now), qs[:3], [a(1, 1, 9, 1), a(2, 2, 9, 1), a(3, 3, 8, 1)], now)
check("strong mock -> promote", r2.next_difficulty == "medium" and r2.overall_score == 8.7)
r3 = build_report(MockSession(num_questions=3, difficulty="easy", started_at=now), [], [], now)
check("empty session report", r3.overall_score == 0 and r3.answered == 0)

# ---- analytics
from app.services.analytics_service import summarize_topics, user_analytics
from app.schemas.analytics import TopicStat
ts = lambda c, t, n, s: TopicStat(category=c, category_name=c.upper(), topic=t, attempts=n, avg_score=s, last_attempt_at=now)
cats, weak, strong = summarize_topics([ts("os", "A", 1, 2.0), ts("os", "B", 3, 6.0), ts("hr", "C", 2, 9.0), ts("hr", "D", 1, 5.0)])
check("category avg weighted by attempts", {c.key: c.avg_score for c in cats} == {"os": 5.0, "hr": 7.7}, cats)
check("weak sorted lowest first, strong highest", [w.topic for w in weak] == ["A", "D"] and [s.topic for s in strong] == ["C"])
sqls = []
class R:
    def one(self): return (0, None, None)
    def __iter__(self): return iter([])
class SqlDB:
    async def execute(self, stmt): sqls.append(str(stmt.compile(dialect=postgresql.dialect()))); return R()
    async def scalar(self, stmt): sqls.append(str(stmt.compile(dialect=postgresql.dialect()))); return 0
out = asyncio.run(user_analytics(SqlDB(), 1))
check("analytics works with no data", out.total_attempts == 0 and out.avg_score is None and out.weekly == [])
check("weekly uses date_trunc + every query scoped to user", "date_trunc" in " ".join(sqls) and all("user_id" in s for s in sqls))

# ---- MockService.next_question (lazy + idempotent + locked)
cat = Category(id=1, slug="cs-fundamentals", name="CS")
class FakeDB:
    def __init__(self, s): self.s = s; self.commits = 0
    async def refresh(self, o): pass
    async def commit(self): self.commits += 1
    async def get(self, model, id):
        if model is Category: return cat
        if model is Question: return Question(id=id, text=f"Q{id}?")
class FakeRag:
    def __init__(self, pool): self.pool = list(pool); self.generated = 0; self.redis = fakeredis.FakeAsyncRedis(decode_responses=True)
    async def pick_unseen(self, uid, c, d, t):
        await asyncio.sleep(0.05)
        return Question(id=self.pool.pop(0), text="pool") if self.pool else None
    async def generate_question(self, *a):
        self.generated += 1; return Question(id=900 + self.generated, text="gen")
s = MockSession(id=uuid.uuid4(), num_questions=3, difficulty="easy", status="in_progress", question_ids=[], topic=None, use_web_search=False)
rag = FakeRag([5]); db = FakeDB(s); svc = MockService(db, rag)
async def concurrent():
    return await asyncio.gather(svc.next_question(s, 1, 0), svc.next_question(s, 1, 0))
(q1, o1), (q2, o2) = asyncio.run(concurrent())
check("prefetch + click for same index add only one question", s.question_ids == [5] and q1.id == q2.id == 5, s.question_ids)
qn, origin = asyncio.run(svc.next_question(s, 1, 1))
check("pool empty -> generates", origin == "generated" and s.question_ids == [5, 901])
for idx, msg in [(3, "no more"), (5, "no more")]:
    try: asyncio.run(svc.next_question(s, 1, idx)); check("index beyond total rejected", False)
    except MockSessionError: pass
check("index beyond total rejected", True)
s2 = MockSession(id=uuid.uuid4(), num_questions=5, difficulty="easy", status="in_progress", question_ids=[1], topic=None, use_web_search=False)
try: asyncio.run(MockService(FakeDB(s2), FakeRag([])).next_question(s2, 1, 3)); check("skip ahead rejected", False)
except MockSessionError: check("can't skip ahead past the next new question", True)
s.status = "finished"
try: asyncio.run(svc.next_question(s, 1, 0)); check("finished rejected", False)
except MockSessionError: check("finished session rejects next", True)

# ---- routes
from fastapi.testclient import TestClient
import app.main as main
from app.core.redis import get_redis
from app.core.deps import get_current_user
from app.routers import mock as mr
from app.schemas.attempt import AttemptResult
from app.services import submission_service as ss
REAL_SUBMIT = ss.submit_answer
async def _noop(): pass
main.init_redis = main.close_redis = _noop
fr = fakeredis.FakeAsyncRedis(decode_responses=True)
user = NS(id=5, role="user", is_active=True)
day = datetime.now(timezone.utc).date().isoformat()
quota = lambda b: int(asyncio.run(fr.get(f"quota:{b}:5:{day}")) or 0)
store = {}
class RouteDB:
    def add(self, o):
        if isinstance(o, MockSession): o.id = uuid.uuid4(); o.status = "in_progress"; o.started_at = now; store[o.id] = o
    async def commit(self): pass
    async def refresh(self, o): pass
async def _db(): yield RouteDB()
fail_first = {"on": False}
class RouteMock:
    rag = NS(get_category=None)
    async def get_owned(self, sid, uid): s = store.get(sid); return s if s and s.user_id == uid else None
    async def category_of(self, s): return cat
    async def next_question(self, s, uid, i):
        if fail_first["on"]: raise rs.DuplicateQuestionError("x")
        s.question_ids = [*s.question_ids, 10 + i]
        return Question(id=10 + i, category_id=1, difficulty="easy", topic="OS", text="Mock Q?", tags=[], estimated_time_sec=60, is_ai_generated=False, created_at=now), "pool"
    async def finish(self, s):
        s.status = "finished"; return build_report(s, [], [], now)
from app.services import rag_service as rs
async def get_cat(slug):
    if slug != "cs-fundamentals": raise rs.CategoryNotFoundError(slug)
    return cat
RouteMock.rag = NS(get_category=get_cat)
from app.db.session import get_db
main.app.dependency_overrides.update({get_redis: lambda: fr, get_current_user: lambda: user, get_db: _db, mr.get_mock_service: lambda: RouteMock()})
c = TestClient(main.app)
body = {"category": "cs-fundamentals", "difficulty": "easy", "num_questions": 3}
r = c.post("/mock/start", json=body)
j = r.json(); sid = j["session_id"]
check("start -> first question", r.status_code == 201 and j["index"] == 0 and j["total"] == 3, r.text)
check("start charges mock quota", quota("mock") == 1)
check("num_questions validated (3-10)", c.post("/mock/start", json={**body, "num_questions": 50}).status_code == 422)
check("unknown category -> 404, no charge", c.post("/mock/start", json={**body, "category": "x"}).status_code == 404 and quota("mock") == 1)
fail_first["on"] = True
r = c.post("/mock/start", json=body)
check("first question fails -> 503, session abandoned, quota refunded", r.status_code == 503 and quota("mock") == 1 and any(s.status == "abandoned" for s in store.values()), (r.status_code, quota("mock")))
fail_first["on"] = False
r = c.post(f"/mock/{sid}/next", json={"index": 1})
check("next question", r.status_code == 200 and r.json()["index"] == 1)
calls = []
async def fake_submit(**kw): calls.append(kw); return AttemptResult(attempt_id=1, question_id=kw["question_id"], question_text="Q", answer_mode="text", user_answer="a", transcript=None, score=7, communication_score=6, confidence_level="high", rubric_coverage=[], incorrect_statements=[], correct_answer="c", simple_explanation="s", missing_points=[], improvement_tips=[], reference_answer="r", follow_up_question=None, speech_stats=None, next_difficulty="easy", created_at=now)
mr.submission_service.submit_answer = fake_submit
r = c.post(f"/mock/{sid}/answer", data={"question_id": "10", "answer_text": "my answer"})
check("answer passes session id to shared submission", r.status_code == 201 and str(calls[-1]["mock_session_id"]) == sid and calls[-1]["question_id"] == 10, r.text)
r = c.post(f"/mock/{sid}/finish")
check("finish returns report", r.status_code == 200 and "verdict" in r.json())
r = c.get(f"/mock/{sid}")
check("get session", r.status_code == 200 and r.json()["status"] == "finished" and r.json()["questions_served"] == 2, r.text)
store[uuid.UUID(sid)].user_id = 99
check("other user's session -> 404", c.get(f"/mock/{sid}").status_code == 404 and c.post(f"/mock/{sid}/finish").status_code == 404)
check("/attempts/analytics route not shadowed by /{attempt_id}", "/attempts/analytics" in main.app.openapi()["paths"])

# mock answers don't use the eval quota (real submission path)
from app.schemas.ai import AnswerEvaluation, RubricCheck
from app.services import attempt_service
from fastapi import BackgroundTasks
class EvalAI:
    async def chat_json(self, *a, **k):
        return AnswerEvaluation(rubric_coverage=[RubricCheck(point="p", status="covered")], score=9, correct_answer="c",
                                simple_explanation="s", communication_score=7, confidence_level="high")
ss.get_ai_provider = lambda: EvalAI()
async def ok_session(*a): return True
async def no_recent(*a, **k): return []
attempt_service.valid_mock_session = ok_session
attempt_service.recent_scores = no_recent
qobj = Question(id=10, category_id=1, difficulty="easy", topic="OS", text="Q?", reference_answer="r", rubric_points=["p"],
                expected_keywords=[], follow_up_question=None, is_active=True)
class SubDB:
    async def get(self, model, id): return qobj
    def add(self, o): o.id = 1; o.created_at = now
    async def commit(self): pass
    async def refresh(self, o): pass
def run(session_id):
    return asyncio.run(REAL_SUBMIT(db=SubDB(), redis=fr, background=BackgroundTasks(), user=user, question_id=10,
                                   answer_text="answer", audio=None, duration_sec=None, mock_session_id=session_id))
before = quota("eval")
res = run(uuid.uuid4())
check("answer inside mock doesn't use eval quota", quota("eval") == before and res.score == 10 and res.remaining_evals_today is None)
run(None)
check("normal answer still uses eval quota", quota("eval") == before + 1)
print("ALL PASSED")
