import json, os, sys
from datetime import datetime, timezone
from types import SimpleNamespace as NS
os.environ.update(DATABASE_URL="postgresql+asyncpg://u:p@localhost/db",
                  JWT_SECRET="test-secret-test-secret-test-secret-123", OPENAI_API_KEY="sk-test", TAVILY_API_KEY="")
sys.path.insert(0, os.getcwd())
import fakeredis
from fastapi.testclient import TestClient

def check(name, cond, extra=""):
    print(("PASS " if cond else "FAIL ") + name + (f"  [{extra}]" if not cond else ""))
    if not cond: sys.exit(1)

def make_pdf(text):
    objs = ["<< /Type /Catalog /Pages 2 0 R >>", "<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
            "<< /Type /Page /Parent 2 0 R /MediaBox [0 0 300 144] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>",
            None, "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>"]
    stream = f"BT /F1 12 Tf 20 100 Td ({text}) Tj ET"
    objs[3] = f"<< /Length {len(stream)} >>\nstream\n{stream}\nendstream"
    out, offs = "%PDF-1.4\n", []
    for i, o in enumerate(objs, 1):
        offs.append(len(out)); out += f"{i} 0 obj\n{o}\nendobj\n"
    x = len(out)
    out += f"xref\n0 {len(objs)+1}\n0000000000 65535 f \n" + "".join(f"{o:010d} 00000 n \n" for o in offs)
    out += f"trailer\n<< /Size {len(objs)+1} /Root 1 0 R >>\nstartxref\n{x}\n%%EOF"
    return out.encode("latin-1")

from app.services.ingest_service import extract_text, slugify, title_from_markdown, IngestError
check("pdf text extracted", "Hello PDF world" in extract_text("a.PDF", make_pdf("Hello PDF world")))
check("markdown decoded", extract_text("n.md", "# Hi\nbody".encode()) == "# Hi\nbody")
try: extract_text("x.docx", b"x"); check("bad type rejected", False)
except IngestError: check("unsupported type rejected", True)
try: extract_text("x.pdf", b"not a pdf"); check("corrupt pdf", False)
except IngestError: check("corrupt pdf -> IngestError", True)
check("slugify", slugify("Operating Systems 101!") == "operating-systems-101")
check("title from markdown", title_from_markdown("\n# My Notes\ntext", "fb") == "My Notes" and title_from_markdown("plain", "fb") == "fb")

import app.main as main
from app.core.redis import get_redis
from app.core.deps import get_current_user
from app.db.session import get_db
from app.routers import admin as adm
from app.models.question import Category, Document, Question
from app.models.note import Note

async def _noop(): pass
main.init_redis = main.close_redis = _noop
user = NS(id=1, role="user", is_active=True)
cat = Category(id=1, slug="hr", name="HR")
class Result:
    def __init__(self, items): self.items = items
    def all(self): return self.items
class FakeDB:
    def __init__(self): self.added, self.executed, self.commits, self.note = [], [], 0, None
    async def scalars(self, stmt):
        s = str(stmt)
        if "FROM categories" in s: return Result([cat])
        if "md5" in s: return Result([__import__("hashlib").md5(b"tell me about yourself.").hexdigest()])
        if "FROM notes" in s: return Result([Note(topic="dbms", title="DBMS", content_md="x", updated_at=datetime.now(timezone.utc))])
        return Result([])
    async def scalar(self, stmt):
        if "FROM notes" in str(stmt):
            return self.note
        if "FROM categories" in str(stmt): return cat if "hr" in str(stmt.compile(compile_kwargs={"literal_binds": True})) else None
    async def execute(self, stmt): self.executed.append(str(stmt))
    async def get(self, model, id):
        return Question(id=id, category_id=1, difficulty="easy", topic="t", text="Q?", tags=[], estimated_time_sec=60,
                        is_ai_generated=False, is_active=True, created_at=datetime.now(timezone.utc)) if id == 1 else None
    def add(self, o): self.added.append(o)
    async def commit(self): self.commits += 1
    async def rollback(self): pass
    async def refresh(self, o): pass
db = FakeDB()
async def _db(): yield db
class FakeAI:
    async def embed(self, texts): return [[0.1] * 3 for _ in texts]
adm.get_ai_provider = lambda: FakeAI()
main.app.dependency_overrides.update({get_redis: lambda: fakeredis.FakeAsyncRedis(decode_responses=True),
                                      get_current_user: lambda: user, get_db: _db})
c = TestClient(main.app)

check("non-admin -> 403", c.post("/admin/ingest", files={"files": ("a.md", b"# x", "text/markdown")}).status_code == 403)
user.role = "admin"
md = ("# Caching Notes\n" + "Cache-aside explained. " * 400).encode()
r = c.post("/admin/ingest", data={"save_as_note": "true"}, files=[("files", ("caching-notes.md", md, "text/markdown")),
                                                                  ("files", ("deck.pdf", make_pdf("PDF content here"), "application/pdf")),
                                                                  ("files", ("bad.docx", b"x", "application/octet-stream"))])
res = r.json()
check("ingest documents 200", r.status_code == 200, r.text)
check("markdown chunked + embedded", res[0]["status"] == "ok" and res[0]["chunks"] >= 2, res[0])
docs = [o for o in db.added if isinstance(o, Document)]
check("chunks embedded and tagged with topic", all(d.embedding for d in docs) and docs[0].topic == "caching-notes" and docs[0].title == "Caching Notes")
check("old chunks of same file replaced", any("DELETE FROM documents" in e for e in db.executed))
check("markdown saved as note", any(isinstance(o, Note) and o.topic == "caching-notes" for o in db.added))
check("pdf ingested (not saved as note)", res[1]["status"] == "ok" and res[1]["chunks"] == 1 and not any(isinstance(o, Note) and "deck" in o.topic for o in db.added))
check("bad file reported, others still processed", res[2]["status"] == "error" and "Unsupported" in res[2]["error"])

bank = {"category": "hr", "questions": [
    {"topic": "teamwork", "difficulty": "easy", "text": "Tell me about yourself.", "reference_answer": "x" * 30, "rubric_points": ["a"]},
    {"topic": "teamwork", "difficulty": "medium", "text": "How do you onboard into a new team?", "reference_answer": "x" * 30, "rubric_points": ["a"]}]}
db.added.clear()
r = c.post("/admin/ingest", data={"kind": "questions"}, files=[("files", ("bank.json", json.dumps(bank).encode(), "application/json")),
                                                               ("files", ("broken.json", b"{not json", "application/json")),
                                                               ("files", ("wrongcat.json", json.dumps({**bank, "category": "nope"}).encode(), "application/json"))])
res = r.json()
check("question bank: new added, existing skipped", res[0]["questions_added"] == 1 and res[0]["questions_skipped"] == 1, res[0])
qs = [o for o in db.added if isinstance(o, Question)]
check("uploaded question embedded + topic canonicalised", qs[0].embedding and qs[0].topic == "Teamwork", (qs[0].topic,))
check("invalid JSON reported", res[1]["status"] == "error")
check("unknown category reported", res[2]["status"] == "error" and "Unknown category" in res[2]["error"])
big = b"x" * (5 * 1024 * 1024 + 1)
check("file > 5MB rejected", c.post("/admin/ingest", files={"files": ("big.md", big, "text/markdown")}).json()[0]["error"] == "File larger than 5 MB")
check("collect without Tavily key -> 400", c.post("/admin/collect", json={"category": "hr", "topic": "Leadership"}).status_code == 400)
r = c.patch("/admin/questions/1", json={"is_active": False})
check("deactivate question", r.status_code == 200 and db.commits > 0)
check("deactivate unknown -> 404", c.patch("/admin/questions/9", json={"is_active": False}).status_code == 404)

check("notes list", c.get("/notes").json()[0]["topic"] == "dbms")
db.note = Note(topic="dbms", title="DBMS", content_md="# DBMS", updated_at=datetime.now(timezone.utc))
r = c.get("/notes/DBMS")
check("note by topic (case-insensitive)", r.status_code == 200 and r.json()["content_md"] == "# DBMS")
db.note = None
check("missing note -> 404", c.get("/notes/nope").status_code == 404)
print("ALL PASSED")
