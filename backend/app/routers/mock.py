import uuid
from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Depends, File, Form, HTTPException, Query, UploadFile, status
from sqlalchemy import select

from app.core.config import get_settings
from app.core.deps import CurrentUser, DbSession, RedisDep
from app.core.rate_limit import consume_daily_quota, refund_daily_quota
from app.core.topics import canonical_topic
from app.models.mock_session import MockSession
from app.models.question import Category
from app.models.resume import Resume
from app.routers.questions import Rag
from app.schemas.attempt import AttemptResult
from app.schemas.mock import (
    MockNextRequest,
    MockQuestion,
    MockReport,
    MockSessionOut,
    MockSessionSummary,
    MockStartRequest,
)
from app.schemas.proctoring import ProctorBatch, ProctorBatchResult
from app.schemas.question import QuestionOut
from app.services import proctoring_service, submission_service
from app.services.ai_service import AIServiceError
from app.services.mock_service import MockService, MockSessionError
from app.services.rag_service import CategoryNotFoundError, DuplicateQuestionError
from app.services.submission_service import MAX_TEXT_CHARS

router = APIRouter(prefix="/mock", tags=["mock"])

MOCK_BUCKET = "mock"


def get_mock_service(db: DbSession, rag: Rag) -> MockService:
    return MockService(db, rag)


Mock = Annotated[MockService, Depends(get_mock_service)]


async def _owned_or_404(mock: MockService, session_id: uuid.UUID, user_id: int) -> MockSession:
    session = await mock.get_owned(session_id, user_id)
    if session is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Mock interview not found")
    return session


async def _serve(mock: MockService, session: MockSession, user_id: int, index: int) -> MockQuestion:
    try:
        question, origin = await mock.next_question(session, user_id, index)
    except MockSessionError as exc:
        raise HTTPException(status.HTTP_409_CONFLICT, str(exc)) from None
    except DuplicateQuestionError:
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE,
            "Couldn't come up with another new question. Try finishing the interview or a different topic.",
        ) from None
    return MockQuestion(
        session_id=session.id, index=index, total=session.num_questions,
        origin=origin, question=QuestionOut.model_validate(question),
        proctored=bool(getattr(session, "proctored", False)),
    )


@router.post("/start", response_model=MockQuestion, status_code=status.HTTP_201_CREATED)
async def start(body: MockStartRequest, user: CurrentUser, db: DbSession, redis: RedisDep, mock: Mock):
    """Create a mock interview and return its first question."""
    plan = None
    try:
        if body.mode == "category":
            if not body.category:
                raise HTTPException(422, "Choose a category.")
            category = await mock.rag.get_category(body.category)
        elif body.mode == "stack":
            if not body.stack:
                raise HTTPException(422, "Pick at least one technology for your stack.")
            plan = []
            for item in body.stack:  # validate every pick up front
                picked = await mock.rag.get_category(item.category)
                plan.append({"category": picked.slug, "topic": canonical_topic(picked.slug, item.topic)})
            category = await mock.rag.get_category("mixed", listed_only=False)
        else:
            if not await db.scalar(select(Resume.id).where(Resume.user_id == user.id)):
                raise HTTPException(status.HTTP_404_NOT_FOUND, "Upload your resume first.")
            category = await mock.rag.get_category("resume", listed_only=False)
    except CategoryNotFoundError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"Unknown category '{exc}'") from None

    charge = user.role != "admin"
    if charge:
        await consume_daily_quota(redis, user.id, MOCK_BUCKET, get_settings().FREE_TIER_DAILY_MOCKS)

    session = MockSession(
        user_id=user.id,
        category_id=category.id,
        difficulty=body.difficulty.value,
        num_questions=body.num_questions,
        topic=(
            canonical_topic(category.slug, body.topic)
            if body.mode == "category" and body.topic and body.topic.strip()
            else None
        ),
        use_web_search=body.use_web_search,
        proctored=body.proctored,
        mode=body.mode,
        plan_json=plan,
        question_ids=[],
    )
    db.add(session)
    await db.commit()
    await db.refresh(session)

    try:
        return await _serve(mock, session, user.id, 0)
    except (HTTPException, AIServiceError):
        # Couldn't even get the first question: don't charge for or keep an empty session.
        session.status = "abandoned"
        await db.commit()
        if charge:
            await refund_daily_quota(redis, user.id, MOCK_BUCKET)
        raise


@router.post("/{session_id}/next", response_model=MockQuestion)
async def next_question(session_id: uuid.UUID, body: MockNextRequest, user: CurrentUser, mock: Mock):
    """Question at `index` (adds one if it's the next new position). Safe to call twice."""
    session = await _owned_or_404(mock, session_id, user.id)
    return await _serve(mock, session, user.id, body.index)


@router.post("/{session_id}/answer", response_model=AttemptResult, status_code=status.HTTP_201_CREATED)
async def answer(
    session_id: uuid.UUID,
    user: CurrentUser,
    db: DbSession,
    redis: RedisDep,
    background: BackgroundTasks,
    question_id: Annotated[int, Form()],
    answer_text: Annotated[str | None, Form(max_length=MAX_TEXT_CHARS)] = None,
    audio: Annotated[UploadFile | None, File()] = None,
    duration_sec: Annotated[int | None, Form(ge=1, le=1800)] = None,
):
    """Answer a question in this mock interview (doesn't use the daily answer quota)."""
    return await submission_service.submit_answer(
        db=db, redis=redis, background=background, user=user, question_id=question_id,
        answer_text=answer_text, audio=audio, duration_sec=duration_sec, mock_session_id=session_id,
    )


@router.post("/{session_id}/finish", response_model=MockReport)
async def finish(session_id: uuid.UUID, user: CurrentUser, mock: Mock):
    """End the interview and build the report card. Calling it again returns the same report."""
    session = await _owned_or_404(mock, session_id, user.id)
    if session.status == "abandoned":
        raise HTTPException(status.HTTP_409_CONFLICT, "This mock interview was abandoned.")
    return await mock.finish(session)


@router.post("/{session_id}/proctor-events", response_model=ProctorBatchResult, status_code=status.HTTP_202_ACCEPTED)
async def proctor_events(
    session_id: uuid.UUID, body: ProctorBatch, user: CurrentUser, db: DbSession, redis: RedisDep, mock: Mock
):
    """Integrity events from the browser during a proctored interview (metadata only, no media)."""
    session = await _owned_or_404(mock, session_id, user.id)
    proctoring_service.require_proctored_in_progress(session)
    return await proctoring_service.record_events(db, redis, session_id, user.id, body)


@router.get("", response_model=list[MockSessionSummary])
async def list_sessions(user: CurrentUser, db: DbSession, limit: int = Query(20, ge=1, le=100)):
    rows = await db.execute(
        select(MockSession, Category)
        .join(Category, Category.id == MockSession.category_id)
        .where(MockSession.user_id == user.id, MockSession.status != "abandoned")
        .order_by(MockSession.started_at.desc())
        .limit(limit)
    )
    return [
        MockSessionSummary(
            id=s.id, mode=s.mode, category=c.slug, category_name=c.name, difficulty=s.difficulty, status=s.status,
            num_questions=s.num_questions,
            overall_score=(s.report_json or {}).get("overall_score"),
            started_at=s.started_at,
        )
        for s, c in rows.all()
    ]


@router.get("/{session_id}", response_model=MockSessionOut)
async def get_session(session_id: uuid.UUID, user: CurrentUser, mock: Mock):
    session = await _owned_or_404(mock, session_id, user.id)
    category = await mock.category_of(session)
    return MockSessionOut(
        id=session.id, mode=session.mode, category=category.slug, category_name=category.name,
        difficulty=session.difficulty, status=session.status, num_questions=session.num_questions,
        questions_served=len(session.question_ids or []), proctored=session.proctored,
        started_at=session.started_at,
        finished_at=session.finished_at,
        report=MockReport.model_validate(session.report_json) if session.report_json else None,
    )
