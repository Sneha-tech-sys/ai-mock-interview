"""Shared ingestion logic for scripts/seed_rag.py and POST /admin/ingest."""

import hashlib
import io
import re
from collections.abc import Awaitable, Callable

from pypdf import PdfReader
from pypdf.errors import PdfReadError
from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.topics import canonical_topic
from app.models.note import Note
from app.models.question import Category, Document, Question
from app.schemas.ingest import SeedFile
from app.services.chunking import chunk_text

EmbedFn = Callable[[list[str]], Awaitable[list[list[float]]]]

TEXT_EXTENSIONS = {".md", ".markdown", ".txt"}
EMBED_BATCH = 100


class IngestError(Exception):
    pass


def text_key(text: str) -> str:
    """Same as the DB's md5(lower(text)) used by the unique question index."""
    return hashlib.md5(text.lower().encode()).hexdigest()


def slugify(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")[:100] or "untitled"


def title_from_markdown(content: str, fallback: str) -> str:
    for line in content.splitlines():
        if line.strip():
            return line.lstrip("# ").strip()[:255] if line.startswith("#") else fallback
    return fallback


def extract_text(filename: str, data: bytes) -> str:
    lower = filename.lower()
    if any(lower.endswith(ext) for ext in TEXT_EXTENSIONS):
        return data.decode("utf-8", errors="replace")
    if lower.endswith(".pdf"):
        try:
            reader = PdfReader(io.BytesIO(data))
            return "\n\n".join((page.extract_text() or "") for page in reader.pages)
        except PdfReadError as exc:
            raise IngestError(f"Could not read PDF: {exc}") from exc
    raise IngestError("Unsupported file type (use .md, .txt or .pdf)")


async def upsert_note(db: AsyncSession, topic: str, title: str, content_md: str) -> None:
    note = await db.scalar(select(Note).where(Note.topic == topic))
    if note is None:
        db.add(Note(topic=topic, title=title, content_md=content_md))
    else:
        note.title, note.content_md = title, content_md


async def ingest_document(
    db: AsyncSession,
    embed: EmbedFn | None,
    title: str,
    source: str,
    topic: str | None,
    text: str,
) -> int:
    """Replace all chunks from `source` with fresh ones. Returns the chunk count.

    If `embed` is None the chunks are stored without embeddings (fill in later with
    embed_missing). Caller commits.
    """
    await db.execute(delete(Document).where(Document.source == source))
    chunks = chunk_text(text, chunk_tokens=500, overlap_tokens=50)
    vectors: list[list[float] | None] = [None] * len(chunks)
    if embed is not None:
        for start in range(0, len(chunks), EMBED_BATCH):
            batch = chunks[start : start + EMBED_BATCH]
            vectors[start : start + len(batch)] = await embed(batch)
    for i, (chunk, vec) in enumerate(zip(chunks, vectors, strict=True)):
        db.add(
            Document(
                title=title, source=source, topic=topic, chunk_index=i, content=chunk, embedding=vec
            )
        )
    return len(chunks)


async def ingest_question_bank(
    db: AsyncSession,
    categories: dict[str, Category],
    seed: SeedFile,
    source: str,
    embed: EmbedFn | None,
) -> tuple[int, int]:
    """Insert questions not already present (by case-insensitive text). Returns (added, skipped).

    Caller commits.
    """
    category = categories.get(seed.category)
    if category is None:
        raise IngestError(f"Unknown category '{seed.category}'")

    existing = set(
        (
            await db.scalars(
                select(func.md5(func.lower(Question.text))).where(Question.category_id == category.id)
            )
        ).all()
    )
    new = []
    for q in seed.questions:
        key = text_key(q.text)
        if key not in existing:
            existing.add(key)
            new.append(q)

    vectors: list[list[float] | None] = [None] * len(new)
    if embed is not None and new:
        for start in range(0, len(new), EMBED_BATCH):
            batch = [q.text for q in new[start : start + EMBED_BATCH]]
            vectors[start : start + len(batch)] = await embed(batch)

    for q, vec in zip(new, vectors, strict=True):
        db.add(
            Question(
                category_id=category.id,
                difficulty=q.difficulty,
                topic=canonical_topic(category.slug, q.topic),
                text=q.text,
                reference_answer=q.reference_answer,
                rubric_points=q.rubric_points,
                expected_keywords=q.expected_keywords,
                tags=q.tags,
                estimated_time_sec=q.estimated_time_sec,
                follow_up_question=q.follow_up_question,
                embedding=vec,
                is_ai_generated=False,
                source=source[:500],
            )
        )
    return len(new), len(seed.questions) - len(new)


async def embed_missing(db: AsyncSession, embed: EmbedFn) -> dict[str, int]:
    """Embed every question/document that has no embedding yet."""
    counts: dict[str, int] = {}
    for model, field in ((Question, "text"), (Document, "content")):
        done = 0
        while True:
            rows = (
                await db.scalars(select(model).where(model.embedding.is_(None)).limit(EMBED_BATCH))
            ).all()
            if not rows:
                break
            vectors = await embed([getattr(r, field) for r in rows])
            for row, vec in zip(rows, vectors, strict=True):
                row.embedding = vec
            await db.commit()
            done += len(rows)
        counts[model.__tablename__] = done
    return counts
