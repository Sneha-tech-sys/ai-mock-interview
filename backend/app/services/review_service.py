"""Spaced-repetition review plan: which topics to practise today, from past scores.

People forget what they practised once. Weak topics come back tomorrow; topics answered
well come back later each time (1 -> 2 -> 4 ... days, up to 60), like flashcard apps.
Pure functions over the attempt history, so the schedule needs no extra table.
"""

from collections import defaultdict
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.attempt import Attempt
from app.models.question import Category, Question
from app.schemas.review import ReviewItem, ReviewPlan

GOOD_SCORE = 7
MASTERED_STREAK = 3
MASTERED_AVG = 8.5
MAX_INTERVAL_DAYS = 60
HISTORY_LIMIT = 2000
SKIP_CATEGORIES = {"resume"}  # personal questions: practised from the resume page


@dataclass(frozen=True)
class Row:
    category: str
    category_name: str
    topic: str
    score: int
    at: datetime


def base_interval(avg: float) -> int:
    if avg < 5:
        return 1
    if avg < 7:
        return 2
    if avg < MASTERED_AVG:
        return 4
    return 7


def practice_streak(days: set[date], today: date) -> int:
    """Consecutive days with practice ending today (or yesterday: today isn't over yet)."""
    day = today if today in days else today - timedelta(days=1)
    streak = 0
    while day in days:
        streak += 1
        day -= timedelta(days=1)
    return streak


def build_plan(rows: list[Row], now: datetime) -> ReviewPlan:
    by_topic: dict[tuple[str, str], list[Row]] = defaultdict(list)
    for r in rows:
        if r.category not in SKIP_CATEGORIES:
            by_topic[(r.category, r.topic)].append(r)

    due, upcoming, mastered = [], [], 0
    for (category, topic), items in by_topic.items():
        items.sort(key=lambda r: r.at)
        recent = [r.score for r in items[-3:]]
        avg = sum(recent) / len(recent)
        good_streak = 0
        for r in reversed(items):
            if r.score < GOOD_SCORE:
                break
            good_streak += 1
        interval = min(MAX_INTERVAL_DAYS, base_interval(avg) * 2 ** max(0, good_streak - 1))
        last = items[-1].at
        due_at = last + timedelta(days=interval)
        is_mastered = good_streak >= MASTERED_STREAK and avg >= MASTERED_AVG
        mastered += is_mastered
        item = ReviewItem(
            category=category, category_name=items[-1].category_name, topic=topic,
            attempts=len(items), recent_avg=round(avg, 1), last_score=items[-1].score,
            last_practised=last, due_at=due_at, interval_days=interval,
            overdue_days=max(0, (now - due_at).days), mastered=is_mastered,
            reason=_reason(avg, good_streak, items[-1].score),
        )
        (due if due_at <= now else upcoming).append(item)

    due.sort(key=lambda i: (i.recent_avg, -i.overdue_days))  # weakest first
    upcoming.sort(key=lambda i: i.due_at)
    days = {r.at.astimezone(UTC).date() for r in rows}
    today = now.astimezone(UTC).date()
    return ReviewPlan(
        due=due[:8], due_count=len(due), upcoming=upcoming[:5], topics_tracked=len(by_topic),
        mastered=mastered, streak_days=practice_streak(days, today), practised_today=today in days,
    )


def _reason(avg: float, streak: int, last: int) -> str:
    if last < 5:
        return f"Last score {last}/10: revisit before it sticks as a weak spot."
    if avg < GOOD_SCORE:
        return f"Recent average {avg:.1f}: not solid yet."
    if streak >= MASTERED_STREAK:
        return "Strong several times in a row: a quick check to keep it fresh."
    return "Good last time: review once more to lock it in."


async def review_plan(db: AsyncSession, user_id: int, now: datetime | None = None) -> ReviewPlan:
    result = await db.execute(
        select(Category.slug, Category.name, Question.topic, Attempt.score, Attempt.created_at)
        .join(Question, Question.id == Attempt.question_id)
        .join(Category, Category.id == Question.category_id)
        .where(Attempt.user_id == user_id, Attempt.score.is_not(None))
        .order_by(Attempt.created_at.desc())
        .limit(HISTORY_LIMIT)
    )
    rows = [Row(*r) for r in result.all()]
    return build_plan(rows, now or datetime.now(UTC))
