"""Database helpers for attempts (kept out of the router so they're easy to swap in tests)."""

import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.attempt import Attempt
from app.models.mock_session import MockSession
from app.models.question import Category, Question


async def recent_scores(db: AsyncSession, user_id: int, category_id: int, limit: int = 3) -> list[int]:
    rows = await db.scalars(
        select(Attempt.score)
        .join(Question, Question.id == Attempt.question_id)
        .where(
            Attempt.user_id == user_id,
            Question.category_id == category_id,
            Attempt.score.is_not(None),
        )
        .order_by(Attempt.created_at.desc(), Attempt.id.desc())
        .limit(limit)
    )
    return list(rows.all())


async def valid_mock_session(
    db: AsyncSession, session_id: uuid.UUID, user_id: int, question_id: int
) -> bool:
    session = await db.get(MockSession, session_id)
    return (
        session is not None
        and session.user_id == user_id
        and session.status == "in_progress"
        and question_id in (session.question_ids or [])
    )


def history_query(user_id: int, category: str | None, difficulty: str | None):
    stmt = (
        select(Attempt, Question, Category.slug)
        .join(Question, Question.id == Attempt.question_id)
        .join(Category, Category.id == Question.category_id)
        .where(Attempt.user_id == user_id)
    )
    if category:
        stmt = stmt.where(Category.slug == category)
    if difficulty:
        stmt = stmt.where(Question.difficulty == difficulty)
    return stmt.order_by(Attempt.created_at.desc(), Attempt.id.desc())
