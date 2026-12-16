"""Resumes: read the file, build a profile with the AI, and write questions about it.

Questions generated from a resume are personal (owner_user_id is set): only their owner can
see them, and they never enter the shared question pool.
"""

import io
import json
import random
import re
import zipfile
from xml.etree import ElementTree

from pypdf import PdfReader
from pypdf.errors import PdfReadError
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.topics import TOPICS
from app.models.question import Category, Question
from app.models.resume import Resume
from app.models.user import User
from app.schemas.ai import GeneratedQuestion
from app.schemas.resume import ResumeOut, ResumeProfile, StackPick
from app.services.ai_service import AIProvider
from app.services.prompts import (
    resume_profile_system_prompt,
    resume_profile_user_prompt,
    resume_question_system_prompt,
    resume_question_user_prompt,
)
from app.services.rag_service import DuplicateQuestionError, tag_for

MAX_RESUME_CHARS = 20_000
MIN_RESUME_CHARS = 200
MAX_GENERATION_ATTEMPTS = 3
_W_NS = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
_CONTACT = re.compile(
    r"[\w.+-]+@[\w-]+\.[\w.-]+"  # emails
    r"|(?:\+?\d[\d\s().-]{7,}\d)"  # phone numbers
    r"|https?://\S+|www\.\S+"  # links
)


class ResumeError(ValueError):
    """The file can't be used as a resume (type, size, unreadable, too short)."""


def _docx_text(data: bytes) -> str:
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            info = z.getinfo("word/document.xml")
            if info.file_size > 10 * 1024 * 1024:  # zip bomb guard
                raise ResumeError("This Word file is too large to read.")
            root = ElementTree.fromstring(z.read(info))
    except (zipfile.BadZipFile, KeyError, ElementTree.ParseError) as exc:
        raise ResumeError("Could not read this Word file.") from exc
    paragraphs = []
    for p in root.iter(f"{_W_NS}p"):
        paragraphs.append("".join(t.text or "" for t in p.iter(f"{_W_NS}t")))
    return "\n".join(paragraphs)


def extract_resume_text(filename: str, data: bytes) -> str:
    """Plain text of a .pdf, .docx or .txt resume, with contact details removed."""
    lower = filename.lower()
    if lower.endswith(".pdf"):
        if not data.startswith(b"%PDF"):
            raise ResumeError("That file isn't a valid PDF.")
        try:
            reader = PdfReader(io.BytesIO(data))
            text = "\n".join((page.extract_text() or "") for page in reader.pages[:10])
        except (PdfReadError, ValueError) as exc:
            raise ResumeError("Could not read this PDF.") from exc
    elif lower.endswith(".docx"):
        text = _docx_text(data)
    elif lower.endswith(".txt") or lower.endswith(".md"):
        text = data.decode("utf-8", errors="replace")
    else:
        raise ResumeError("Upload a PDF, Word (.docx) or text file.")

    text = re.sub(r"[ \t]+", " ", _CONTACT.sub(" ", text))
    text = re.sub(r"\n\s*\n+", "\n\n", text).strip()
    if len(text) < MIN_RESUME_CHARS:
        raise ResumeError(
            "We couldn't find enough text in this file. If it's a scanned image, upload a text-based PDF."
        )
    return text[:MAX_RESUME_CHARS]


def suggested_stack(profile: ResumeProfile) -> list[StackPick]:
    """Match the profile's technologies to the app's topics (case-insensitive, loose)."""
    mentioned = {
        _norm(s)
        for s in [*profile.languages, *profile.frontend, *profile.backend, *profile.databases,
                  *profile.devops, *profile.other_skills]
        + [s for p in profile.projects for s in p.stack]
    }
    picks = []
    for category, topics in TOPICS.items():
        if category == "hr":
            continue
        for topic in topics:
            key = _norm(topic)
            if key in mentioned or any(key and key in m.split() for m in mentioned):
                picks.append(StackPick(category=category, topic=topic))
    return picks


def _norm(s: str) -> str:
    return re.sub(r"[^a-z0-9+#]+", " ", s.lower().replace(".js", "js")).strip()


def to_out(resume: Resume) -> ResumeOut:
    profile = ResumeProfile.model_validate(resume.profile_json)
    return ResumeOut(
        filename=resume.filename,
        updated_at=resume.updated_at,
        profile=profile,
        suggested_stack=suggested_stack(profile),
    )


async def build_profile(ai: AIProvider, text: str) -> ResumeProfile:
    return await ai.chat_json(
        resume_profile_system_prompt(), resume_profile_user_prompt(text), ResumeProfile, temperature=0
    )


async def save_resume(db: AsyncSession, user: User, filename: str, text: str, profile: ResumeProfile) -> Resume:
    resume = await db.scalar(select(Resume).where(Resume.user_id == user.id))
    safe_name = re.sub(r"[^\w.\- ]+", "_", filename)[-120:] or "resume"
    if resume is None:
        resume = Resume(user_id=user.id, filename=safe_name, text=text, profile_json=profile.model_dump())
        db.add(resume)
    else:
        resume.filename, resume.text, resume.profile_json = safe_name, text, profile.model_dump()
    await db.commit()
    await db.refresh(resume)
    return resume


def focus_options(profile: ResumeProfile) -> list[str]:
    projects = [f"their project \"{p.name}\"" for p in profile.projects]
    skills = [*profile.languages, *profile.frontend, *profile.backend, *profile.databases, *profile.devops]
    roles = [
        f"their work as {e.role}" + (f" at {e.organisation}" if e.organisation else "") for e in profile.experience
    ]
    # Projects first: they make the most interview-like questions.
    return projects * 2 + roles + [f"how they used {s}" for s in skills] or ["their background"]


async def generate_resume_question(
    db: AsyncSession,
    ai: AIProvider,
    embed,
    user_id: int,
    resume: Resume,
    difficulty: str,
    focus: str | None = None,
) -> tuple[Question, str]:
    """A new personal question about the user's resume."""
    profile = ResumeProfile.model_validate(resume.profile_json)
    category = await db.scalar(select(Category).where(Category.slug == "resume"))
    focus = (focus or "").strip() or random.choice(focus_options(profile))

    rows = await db.scalars(
        select(Question.text)
        .where(Question.owner_user_id == user_id)
        .order_by(Question.id.desc())
        .limit(30)
    )
    avoid = list(rows.all())
    system = resume_question_system_prompt(focus, difficulty, profile.level or "junior")
    profile_json = json.dumps(profile.model_dump(), ensure_ascii=False)

    for _ in range(MAX_GENERATION_ATTEMPTS):
        generated = await ai.chat_json(
            system, resume_question_user_prompt(profile_json, avoid), GeneratedQuestion, temperature=0.9
        )
        if generated.question in avoid:
            continue
        [vec] = await embed([generated.question])
        topic = re.sub(r'^(their project "|their work as |how they used )|"$', "", focus)[:100] or "Resume"
        question = Question(
            category_id=category.id,
            owner_user_id=user_id,
            difficulty=difficulty,
            topic=topic,
            text=generated.question,
            reference_answer=generated.reference_answer,
            rubric_points=generated.rubric_points,
            expected_keywords=generated.expected_keywords,
            tags=["resume", tag_for(topic)],
            estimated_time_sec=generated.estimated_time_sec,
            follow_up_question=generated.follow_up_question,
            embedding=vec,
            is_ai_generated=True,
            source="resume",
        )
        db.add(question)
        try:
            await db.commit()
        except IntegrityError:  # same text already exists in the resume category
            await db.rollback()
            avoid.append(generated.question)
            continue
        await db.refresh(question)
        return question, focus
    raise DuplicateQuestionError("Couldn't write a new resume question; try another focus.")
