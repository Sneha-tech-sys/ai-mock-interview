"""Per-user analytics from attempts, grouped by topic, category, difficulty and week.

Weak areas are topics with a low average score. (Simpler and easier to explain than
clustering embeddings, and it maps directly onto "practise this topic".)
"""

from datetime import UTC, datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.attempt import Attempt
from app.models.mock_session import MockSession
from app.models.question import Category, Question
from app.schemas.analytics import AnalyticsOut, GroupStat, TopicStat, WeekStat

WEAK_BELOW = 6.0
STRONG_FROM = 8.0
WEEKS = 12
DIFFICULTY_LABELS = {"easy": "Easy", "medium": "Medium", "hard": "Hard"}


def _round(v) -> float | None:
    return None if v is None else round(float(v), 1)


def summarize_topics(topics: list[TopicStat]) -> tuple[list[GroupStat], list[TopicStat], list[TopicStat]]:
    """Category averages (weighted by attempts), weakest topics, strongest topics."""
    totals: dict[str, list] = {}
    for t in topics:
        entry = totals.setdefault(t.category, [t.category_name, 0, 0.0])
        entry[1] += t.attempts
        entry[2] += t.avg_score * t.attempts
    by_category = [
        GroupStat(key=slug, label=name, attempts=n, avg_score=round(total / n, 1))
        for slug, (name, n, total) in totals.items()
    ]
    by_category.sort(key=lambda g: g.label)
    weak = sorted((t for t in topics if t.avg_score < WEAK_BELOW), key=lambda t: (t.avg_score, -t.attempts))[:5]
    strong = sorted((t for t in topics if t.avg_score >= STRONG_FROM), key=lambda t: (-t.avg_score, -t.attempts))[:5]
    return by_category, weak, strong


async def user_analytics(db: AsyncSession, user_id: int) -> AnalyticsOut:
    scored = (Attempt.user_id == user_id, Attempt.score.is_not(None))

    overall = (
        await db.execute(
            select(
                func.count(Attempt.id), func.avg(Attempt.score), func.avg(Attempt.communication_score)
            ).where(*scored)
        )
    ).one()

    since = datetime.now(UTC) - timedelta(days=7)
    last_week = await db.scalar(select(func.count(Attempt.id)).where(*scored, Attempt.created_at >= since))

    mocks_done = await db.scalar(
        select(func.count(MockSession.id)).where(MockSession.user_id == user_id, MockSession.status == "finished")
    )

    topic_rows = await db.execute(
        select(
            Category.slug,
            Category.name,
            Question.topic,
            func.count(Attempt.id).label("n"),
            func.avg(Attempt.score).label("avg"),
            func.max(Attempt.created_at).label("last"),
        )
        .join(Question, Question.id == Attempt.question_id)
        .join(Category, Category.id == Question.category_id)
        .where(*scored)
        .group_by(Category.slug, Category.name, Question.topic)
    )
    topics = [
        TopicStat(
            category=r.slug, category_name=r.name, topic=r.topic,
            attempts=r.n, avg_score=_round(r.avg), last_attempt_at=r.last,
        )
        for r in topic_rows
    ]
    topics.sort(key=lambda t: (t.category_name, t.topic))

    difficulty_rows = await db.execute(
        select(Question.difficulty, func.count(Attempt.id).label("n"), func.avg(Attempt.score).label("avg"))
        .join(Question, Question.id == Attempt.question_id)
        .where(*scored)
        .group_by(Question.difficulty)
    )
    order = list(DIFFICULTY_LABELS)
    by_difficulty = sorted(
        (
            GroupStat(key=r.difficulty, label=DIFFICULTY_LABELS.get(r.difficulty, r.difficulty),
                      attempts=r.n, avg_score=_round(r.avg))
            for r in difficulty_rows
        ),
        key=lambda g: order.index(g.key) if g.key in order else 99,
    )

    week = func.date_trunc("week", Attempt.created_at).label("week")
    week_rows = await db.execute(
        select(week, func.count(Attempt.id).label("n"), func.avg(Attempt.score).label("avg"))
        .where(*scored)
        .group_by(week)
        .order_by(week.desc())
        .limit(WEEKS)
    )
    weekly = [WeekStat(week_start=r.week, attempts=r.n, avg_score=_round(r.avg)) for r in week_rows]
    weekly.reverse()

    by_category, weak, strong = summarize_topics(topics)
    return AnalyticsOut(
        total_attempts=overall[0] or 0,
        avg_score=_round(overall[1]),
        avg_communication=_round(overall[2]),
        attempts_last_7_days=last_week or 0,
        mock_interviews_completed=mocks_done or 0,
        by_category=by_category,
        by_difficulty=by_difficulty,
        by_topic=topics,
        weekly=weekly,
        weak_topics=weak,
        strong_topics=strong,
    )
