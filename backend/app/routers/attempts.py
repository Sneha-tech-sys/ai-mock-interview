import uuid
from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, File, Form, HTTPException, Query, UploadFile, status

from app.core.deps import CurrentUser, DbSession, RedisDep
from app.models.attempt import Attempt
from app.models.question import Question
from app.schemas.analytics import AnalyticsOut
from app.schemas.attempt import AttemptResult, AttemptSummary
from app.schemas.question import Difficulty
from app.services import analytics_service, attempt_service, submission_service
from app.services.submission_service import MAX_TEXT_CHARS

router = APIRouter(prefix="/attempts", tags=["attempts"])


@router.post("/{question_id}/submit", response_model=AttemptResult, status_code=status.HTTP_201_CREATED)
async def submit_answer(
    question_id: int,
    user: CurrentUser,
    db: DbSession,
    redis: RedisDep,
    background: BackgroundTasks,
    answer_text: Annotated[str | None, Form(max_length=MAX_TEXT_CHARS)] = None,
    audio: Annotated[UploadFile | None, File()] = None,
    duration_sec: Annotated[int | None, Form(ge=1, le=1800)] = None,
    mock_session_id: Annotated[uuid.UUID | None, Form()] = None,
):
    """Submit a typed answer (`answer_text`) or a recording (`audio`), as multipart/form-data."""
    return await submission_service.submit_answer(
        db=db, redis=redis, background=background, user=user, question_id=question_id,
        answer_text=answer_text, audio=audio, duration_sec=duration_sec, mock_session_id=mock_session_id,
    )


@router.get("/history", response_model=list[AttemptSummary])
async def history(
    user: CurrentUser,
    db: DbSession,
    category: str | None = None,
    difficulty: Difficulty | None = None,
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
):
    stmt = attempt_service.history_query(user.id, category, difficulty.value if difficulty else None)
    rows = await db.execute(stmt.limit(limit).offset(offset))
    return [
        AttemptSummary(
            id=a.id,
            question_id=q.id,
            question_text=q.text,
            category=slug,
            topic=q.topic,
            difficulty=q.difficulty,
            answer_mode=a.answer_mode,
            score=a.score,
            communication_score=a.communication_score,
            created_at=a.created_at,
        )
        for a, q, slug in rows.all()
    ]


# Declared before /{attempt_id} so "analytics" isn't parsed as an id.
@router.get("/analytics", response_model=AnalyticsOut)
async def analytics(user: CurrentUser, db: DbSession):
    return await analytics_service.user_analytics(db, user.id)


@router.get("/{attempt_id}", response_model=AttemptResult)
async def get_attempt(attempt_id: int, user: CurrentUser, db: DbSession):
    attempt = await db.get(Attempt, attempt_id)
    if attempt is None or attempt.user_id != user.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Attempt not found")
    question = await db.get(Question, attempt.question_id)
    return submission_service.build_result(attempt, question)
