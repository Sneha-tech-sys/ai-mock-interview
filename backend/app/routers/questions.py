from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select

from app.core.config import get_settings
from app.core.deps import CurrentUser, DbSession, RedisDep
from app.core.rate_limit import consume_daily_quota, refund_daily_quota
from app.models.question import Category, Question
from app.models.user import User
from app.schemas.question import (
    Difficulty,
    GenerateQuestionRequest,
    QuestionOut,
    QuestionServed,
)
from app.services.ai_service import AIServiceError, get_ai_provider
from app.services.rag_service import CategoryNotFoundError, DuplicateQuestionError, RagService
from app.services.web_search_service import WebSearchService

router = APIRouter(prefix="/questions", tags=["questions"])

GENERATE_BUCKET = "generate"


def get_rag_service(db: DbSession, redis: RedisDep) -> RagService:
    return RagService(db, redis, get_ai_provider(), WebSearchService(redis))


Rag = Annotated[RagService, Depends(get_rag_service)]


async def _category_or_404(rag: RagService, slug: str) -> Category:
    try:
        return await rag.get_category(slug)
    except CategoryNotFoundError:
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"Unknown category '{slug}'") from None


async def _generate(rag: RagService, redis, user: User, category: Category, body: GenerateQuestionRequest):
    """Generate a fresh question, charging the user's daily quota (refunded on failure)."""
    if user.role != "admin":
        await consume_daily_quota(
            redis, user.id, GENERATE_BUCKET, get_settings().FREE_TIER_DAILY_GENERATIONS
        )
    try:
        return await rag.generate_question(
            user.id, category, body.difficulty.value, body.topic, body.use_web_search
        )
    except DuplicateQuestionError:
        await refund_daily_quota(redis, user.id, GENERATE_BUCKET)
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE,
            "Couldn't come up with a new question on this topic. Try a different topic.",
        ) from None
    except AIServiceError:
        await refund_daily_quota(redis, user.id, GENERATE_BUCKET)
        raise


@router.get("", response_model=list[QuestionOut])
async def list_questions(
    db: DbSession,
    _: CurrentUser,
    category: str | None = None,
    difficulty: Difficulty | None = None,
    topic: str | None = None,
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
):
    stmt = select(Question).where(Question.is_active.is_(True), Question.owner_user_id.is_(None))
    if category:
        stmt = stmt.join(Category).where(Category.slug == category)
    if difficulty:
        stmt = stmt.where(Question.difficulty == difficulty.value)
    if topic:
        stmt = stmt.where(Question.topic.ilike(topic))
    result = await db.scalars(stmt.order_by(Question.id).limit(limit).offset(offset))
    return result.all()


@router.post("/next", response_model=QuestionServed)
async def next_question(body: GenerateQuestionRequest, user: CurrentUser, rag: Rag, redis: RedisDep):
    """Recommended entry point: an unseen stored question, or a fresh one if none is left."""
    category = await _category_or_404(rag, body.category)
    question = await rag.pick_unseen(user.id, category, body.difficulty.value, body.topic)
    if question is not None:
        return QuestionServed(question=QuestionOut.model_validate(question), origin="pool")
    question = await _generate(rag, redis, user, category, body)
    return QuestionServed(question=QuestionOut.model_validate(question), origin="generated")


@router.post("/generate", response_model=QuestionServed, status_code=status.HTTP_201_CREATED)
async def generate_question(body: GenerateQuestionRequest, user: CurrentUser, rag: Rag, redis: RedisDep):
    """Always generate a brand-new question (RAG + optional web search)."""
    category = await _category_or_404(rag, body.category)
    question = await _generate(rag, redis, user, category, body)
    return QuestionServed(question=QuestionOut.model_validate(question), origin="generated")


@router.get("/{question_id}", response_model=QuestionOut)
async def get_question(question_id: int, db: DbSession, user: CurrentUser):
    question = await db.get(Question, question_id)
    if question is None or not question.is_active or not question.visible_to(user.id):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Question not found")
    return question
