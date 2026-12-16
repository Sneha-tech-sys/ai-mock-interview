import json
from pathlib import PurePath
from typing import Annotated, Literal

from fastapi import APIRouter, File, Form, HTTPException, UploadFile, status
from pydantic import ValidationError
from sqlalchemy import select

from app.core.config import get_settings
from app.core.deps import AdminUser, DbSession, RedisDep
from app.models.question import Category, Question
from app.schemas.ingest import (
    CollectRequest,
    CollectResponse,
    IngestFileResult,
    QuestionStatusUpdate,
    SeedFile,
)
from app.schemas.question import QuestionOut
from app.services.ai_service import embed_cached, get_ai_provider
from app.services.ingest_service import (
    IngestError,
    extract_text,
    ingest_document,
    ingest_question_bank,
    slugify,
    title_from_markdown,
    upsert_note,
)
from app.services.question_collector import CollectStats, collect_topic
from app.services.web_search_service import WebSearchService

router = APIRouter(prefix="/admin", tags=["admin"])

MAX_FILES = 10
MAX_FILE_BYTES = 5 * 1024 * 1024


@router.post("/ingest", response_model=list[IngestFileResult])
async def ingest(
    _: AdminUser,
    db: DbSession,
    redis: RedisDep,
    files: Annotated[list[UploadFile], File(description=".md/.txt/.pdf documents or .json question banks")],
    kind: Annotated[Literal["document", "questions"], Form()] = "document",
    topic: Annotated[str | None, Form(max_length=100)] = None,
    save_as_note: Annotated[bool, Form()] = False,
):
    """Upload documents (chunked + embedded into the RAG store) or question-bank JSON files."""
    if len(files) > MAX_FILES:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, f"At most {MAX_FILES} files per request")

    ai = get_ai_provider()

    async def embed(texts: list[str]) -> list[list[float]]:
        return await embed_cached(redis, ai, texts)

    categories = {c.slug: c for c in (await db.scalars(select(Category))).all()}
    results: list[IngestFileResult] = []

    for upload in files:
        name = PurePath(upload.filename or "upload").name
        data = await upload.read(MAX_FILE_BYTES + 1)
        if len(data) > MAX_FILE_BYTES:
            results.append(IngestFileResult(filename=name, status="error", error="File larger than 5 MB"))
            continue
        try:
            if kind == "questions":
                seed = SeedFile.model_validate(json.loads(data.decode("utf-8")))
                added, skipped = await ingest_question_bank(db, categories, seed, f"upload/{name}", embed)
                await db.commit()
                results.append(IngestFileResult(
                    filename=name, status="ok", questions_added=added, questions_skipped=skipped
                ))
            else:
                text = extract_text(name, data)
                if not text.strip():
                    raise IngestError("No text found (scanned PDFs are not supported)")
                doc_topic = slugify(topic) if topic else slugify(PurePath(name).stem)
                title = title_from_markdown(text, PurePath(name).stem.replace("-", " ").title())
                chunks = await ingest_document(db, embed, title, f"upload/{name}", doc_topic, text)
                if save_as_note and not name.lower().endswith(".pdf"):
                    await upsert_note(db, doc_topic, title, text)
                await db.commit()
                results.append(IngestFileResult(filename=name, status="ok", chunks=chunks))
        except (IngestError, ValidationError, json.JSONDecodeError, UnicodeDecodeError) as exc:
            await db.rollback()
            results.append(IngestFileResult(filename=name, status="error", error=str(exc)[:500]))
    return results


@router.post("/collect", response_model=CollectResponse)
async def collect(body: CollectRequest, _: AdminUser, db: DbSession, redis: RedisDep):
    """Collect questions for one topic from the web (Tavily) into the question pool."""
    if not get_settings().TAVILY_API_KEY:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "TAVILY_API_KEY is not configured")
    category = await db.scalar(select(Category).where(Category.slug == body.category))
    if category is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"Unknown category '{body.category}'")

    ai = get_ai_provider()

    async def embed(texts: list[str]) -> list[list[float]]:
        return await embed_cached(redis, ai, texts)

    stats = await collect_topic(
        db, ai, WebSearchService(redis), embed, category, body.topic,
        per_topic=body.per_topic, dry_run=body.dry_run, stats=CollectStats(), log=lambda _: None,
    )
    return CollectResponse(**vars(stats), dry_run=body.dry_run)


@router.patch("/questions/{question_id}", response_model=QuestionOut)
async def set_question_status(
    question_id: int, body: QuestionStatusUpdate, _: AdminUser, db: DbSession
):
    """Hide (or restore) a bad question without deleting users' attempts on it."""
    question = await db.get(Question, question_id)
    if question is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Question not found")
    question.is_active = body.is_active
    await db.commit()
    await db.refresh(question)
    return question
