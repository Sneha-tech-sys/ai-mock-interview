import asyncio, os, sys
os.environ.update(DATABASE_URL="postgresql+asyncpg://u:p@localhost/db",
                  JWT_SECRET="test-secret-test-secret-test-secret-123",
                  OPENAI_API_KEY="sk-test")
sys.path.insert(0, os.getcwd())
import fakeredis
from fastapi.testclient import TestClient
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker
import app.main as main
from app.core.redis import get_redis
from app.db.session import get_db
from app.db.base import Base
import app.models  # noqa

fake = fakeredis.FakeAsyncRedis(decode_responses=True)
async def _noop(): pass
main.init_redis = _noop; main.close_redis = _noop

eng = create_async_engine("sqlite+aiosqlite:///:memory:")
Session = async_sessionmaker(eng, expire_on_commit=False)
async def setup():
    async with eng.begin() as c:
        await c.run_sync(lambda s: Base.metadata.tables["users"].create(s))
asyncio.run(setup())
async def _db():
    async with Session() as s: yield s
main.app.dependency_overrides[get_db] = _db
main.app.dependency_overrides[get_redis] = lambda: fake

c = TestClient(main.app)
def check(name, cond):
    print(("PASS " if cond else "FAIL ") + name)
    if not cond: sys.exit(1)

r = c.post("/auth/signup", json={"email": "A@Example.com", "password": "password123", "full_name": "A"})
check("signup 201", r.status_code == 201)
check("refresh cookie httponly", "httponly" in r.headers["set-cookie"].lower() and "path=/auth" in r.headers["set-cookie"].lower())
access = r.json()["access_token"]
check("duplicate signup 409", c.post("/auth/signup", json={"email": "a@example.com", "password": "password123"}).status_code == 409)
check("short password 422", c.post("/auth/signup", json={"email": "b@x.com", "password": "short"}).status_code == 422)
me = c.get("/auth/me", headers={"Authorization": f"Bearer {access}"})
check("me 200 + lowercased email", me.status_code == 200 and me.json()["email"] == "a@example.com")
check("me without token 401", c.get("/auth/me").status_code == 401)
check("wrong password 401", c.post("/auth/login", json={"email": "a@example.com", "password": "nope12345"}).status_code == 401)
check("unknown email 401", c.post("/auth/login", json={"email": "z@x.com", "password": "nope12345"}).status_code == 401)
r = c.post("/auth/login", json={"email": "a@example.com", "password": "password123"})
check("login 200", r.status_code == 200)
old_refresh = c.cookies.get("refresh_token")

r = c.post("/auth/refresh")
check("refresh rotates", r.status_code == 200 and c.cookies.get("refresh_token") != old_refresh)
new_refresh = c.cookies.get("refresh_token")
check("refresh token rejected as access", c.get("/auth/me", headers={"Authorization": f"Bearer {new_refresh}"}).status_code == 401)

# Replay the old (already used) refresh token -> reuse detected -> all sessions revoked
print([(k.name,k.domain,k.path) for k in c.cookies.jar]); c.cookies.clear(); c.cookies.set("refresh_token", old_refresh)
check("reused refresh 401", c.post("/auth/refresh").status_code == 401)
c.cookies.clear(); c.cookies.set("refresh_token", new_refresh)
check("other sessions revoked after reuse", c.post("/auth/refresh").status_code == 401)

r = c.post("/auth/login", json={"email": "a@example.com", "password": "password123"})
check("logout 204", c.post("/auth/logout").status_code == 204)
check("refresh after logout 401", c.post("/auth/refresh").status_code == 401)

# ---- rate limit
from app.core.rate_limit import consume_daily_quota, refund_daily_quota
from fastapi import HTTPException
async def rl():
    r = fakeredis.FakeAsyncRedis(decode_responses=True)
    rem = [await consume_daily_quota(r, 1, "eval", 2) for _ in range(2)]
    try:
        await consume_daily_quota(r, 1, "eval", 2); return False
    except HTTPException as e:
        assert e.status_code == 429 and "Retry-After" in e.headers
    await refund_daily_quota(r, 1, "eval")
    return rem == [1, 0] and await consume_daily_quota(r, 1, "eval", 2) == 0
check("daily quota + refund", asyncio.run(rl()))

# ---- AI service: invalid JSON is retried, embeddings cached
from types import SimpleNamespace as NS
from app.services.ai_service import OpenAIProvider, embed_cached, AIServiceError
from app.schemas.ai import AnswerEvaluation
good = '{"score":7,"correct_answer":"x","simple_explanation":"y","missing_points":[],"improvement_tips":[],"communication_score":6,"confidence_level":"medium"}'
replies = iter(['{"score": 15}', good])
calls = {"chat": 0, "embed": 0}
async def fake_create(**kw):
    calls["chat"] += 1
    return NS(choices=[NS(message=NS(content=next(replies)))])
async def fake_embed(model, input):
    calls["embed"] += len(input)
    return NS(data=[NS(index=i, embedding=[float(i)]) for i in range(len(input))])
p = OpenAIProvider()
p.client = NS(chat=NS(completions=NS(create=fake_create)), embeddings=NS(create=fake_embed))
res = asyncio.run(p.chat_json("Evaluate.", "answer", AnswerEvaluation))
check("chat_json retries bad JSON then validates", res.score == 7 and calls["chat"] == 2)
replies = iter(['nope', 'still nope'])
try:
    asyncio.run(p.chat_json("s", "u", AnswerEvaluation)); check("raises after 2 bad", False)
except AIServiceError: check("raises AIServiceError after 2 bad replies", True)
async def emb():
    r = fakeredis.FakeAsyncRedis(decode_responses=True)
    a = await embed_cached(r, p, ["x", "y"])
    b = await embed_cached(r, p, ["y", "x", "z"])
    return a, b
a, b = asyncio.run(emb())
check("embedding cache reuses vectors", calls["embed"] == 3 and b[0] == a[1] and b[1] == a[0] and len(b) == 3)
# ---- security hardening
r = c.get("/auth/me")  # 401, but headers apply to every response
check("security headers on API", r.headers.get("x-content-type-options") == "nosniff"
      and r.headers.get("x-frame-options") == "DENY" and "default-src 'none'" in r.headers.get("content-security-policy", ""))
codes = [c.post("/auth/login", json={"email": "victim@example.com", "password": f"guess{i}"}).status_code for i in range(11)]
check("login brute force limited per account", codes[:10] == [401] * 10 and codes[10] == 429)
check("429 says when to retry", c.post("/auth/login", json={"email": "victim@example.com", "password": "x"}).headers.get("retry-after"))
check("other accounts not blocked", c.post("/auth/login", json={"email": "other@example.com", "password": "nope"}).status_code == 401)
# A stale refresh cookie (old path / old secret) must not shadow the real one
c.cookies.clear()
r = c.post("/auth/signup", json={"email": "stale-cookie@example.com", "password": "Sup3r-Secret-pw"})
check("signup expires legacy path=/ cookie", any("path=/;" in h.lower() or h.lower().endswith("path=/")
      for h in r.headers.get_list("set-cookie")))
good = c.cookies.get("refresh_token"); c.cookies.clear()
stale = "eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiIxIiwidHlwZSI6InJlZnJlc2gifQ.bad-signature"
r = c.post("/auth/refresh", headers={"Cookie": f"refresh_token={stale}; refresh_token={good}"})
check("refresh skips a stale duplicate cookie", r.status_code == 200)
print("ALL PASSED")
