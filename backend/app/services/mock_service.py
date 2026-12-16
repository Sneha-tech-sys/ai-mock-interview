"""Mock interview sessions: a fixed number of questions served one at a time, then a report.

Questions are added to the session lazily (`next_question`), so the frontend can fetch
question N+1 in the background while the user answers question N, instead of waiting
for several generations up front.
"""

from collections import defaultdict
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.attempt import Attempt
from app.models.mock_session import MockSession
from app.models.question import Category, Question
from app.models.resume import Resume
from app.schemas.mock import MockReport, ReportRow
from app.services.proctoring_service import integrity_for
from app.services.rag_service import RagService
from app.services.resume_service import generate_resume_question
from app.services.scoring import suggest_next_difficulty

LOCK_TIMEOUT_SEC = 120


class MockSessionError(Exception):
    """Invalid request for this session (wrong index, finished, ...)."""


def verdict_for(score: float) -> str:
    if score >= 8:
        return "Interview-ready: strong, complete answers."
    if score >= 6:
        return "Almost there: solid basics, tighten the details."
    if score >= 4:
        return "Keep practising: several key points were missing."
    return "Focus on fundamentals: review the notes and retry at an easier level."


def build_report(
    session: MockSession,
    questions: list[Question],
    attempts: list[Attempt],
    finished_at: datetime,
) -> MockReport:
    """Pure function: report from the session's questions and attempts (latest attempt wins)."""
    latest: dict[int, Attempt] = {}
    for a in sorted(attempts, key=lambda a: (a.created_at, a.id)):
        latest[a.question_id] = a

    rows, scores, comms, missing = [], [], [], []
    topic_scores: dict[str, list[int]] = defaultdict(list)
    for i, q in enumerate(questions):
        a = latest.get(q.id)
        rows.append(ReportRow(
            index=i, question_id=q.id, question_text=q.text, topic=q.topic,
            attempt_id=a.id if a else None,
            score=a.score if a else None,
            communication_score=a.communication_score if a else None,
        ))
        if a and a.score is not None:
            scores.append(a.score)
            topic_scores[q.topic].append(a.score)
            if a.communication_score is not None:
                comms.append(a.communication_score)
            for point in (a.feedback_json or {}).get("missing_points", []):
                if point not in missing:
                    missing.append(point)

    total = session.num_questions
    overall = round(sum(scores) / total, 1) if total else 0.0
    topic_avg = {t: sum(s) / len(s) for t, s in topic_scores.items()}
    started = session.started_at or finished_at
    return MockReport(
        overall_score=overall,
        answered=len(scores),
        total=total,
        avg_communication=round(sum(comms) / len(comms), 1) if comms else None,
        duration_sec=max(0, int((finished_at - started).total_seconds())),
        verdict=verdict_for(overall),
        strengths=sorted(t for t, avg in topic_avg.items() if avg >= 8),
        weak_topics=sorted(t for t, avg in topic_avg.items() if avg <= 5),
        top_missing_points=missing[:5],
        # Based on the overall score, where skipped questions count as 0.
        next_difficulty=suggest_next_difficulty(session.difficulty, [round(overall)]),
        questions=rows,
    )


class MockService:
    def __init__(self, db: AsyncSession, rag: RagService) -> None:
        self.db = db
        self.rag = rag

    async def get_owned(self, session_id, user_id: int) -> MockSession | None:
        session = await self.db.get(MockSession, session_id)
        return session if session is not None and session.user_id == user_id else None

    async def category_of(self, session: MockSession) -> Category:
        return await self.db.get(Category, session.category_id)

    async def next_question(self, session: MockSession, user_id: int, index: int) -> tuple[Question, str]:
        """Return the question at `index`, adding a new one to the session if needed.

        Idempotent: asking for an index already served returns the same question. A Redis
        lock per session stops a prefetch and a click from both adding a question.
        """
        if session.status != "in_progress":
            raise MockSessionError("This mock interview has already finished.")
        if index >= session.num_questions:
            raise MockSessionError("There are no more questions in this mock interview.")

        async with self.rag.redis.lock(f"lock:mock:{session.id}", timeout=LOCK_TIMEOUT_SEC,
                                       blocking_timeout=LOCK_TIMEOUT_SEC):
            await self.db.refresh(session)
            served = list(session.question_ids or [])
            if index < len(served):  # already served (e.g. prefetched): return it again
                return await self.db.get(Question, served[index]), "pool"
            if index > len(served):
                raise MockSessionError("Answer the current question first.")

            question, origin = await self._new_question(session, user_id, index)
            # Reassign (not append) so SQLAlchemy sees the ARRAY change.
            session.question_ids = [*served, question.id]
            await self.db.commit()
            return question, origin

    async def _new_question(self, session: MockSession, user_id: int, index: int) -> tuple[Question, str]:
        if session.mode == "resume":
            resume = await self.db.scalar(select(Resume).where(Resume.user_id == user_id))
            if resume is None:
                raise MockSessionError("Your resume was deleted; upload it again to continue.")
            question, _ = await generate_resume_question(
                self.db, self.rag.ai, self.rag.embed, user_id, resume, session.difficulty
            )
            return question, "generated"

        if session.mode == "stack" and session.plan_json:
            pick = session.plan_json[index % len(session.plan_json)]
            category = await self.rag.get_category(pick["category"])
            topic = pick["topic"]
        else:
            category = await self.category_of(session)
            topic = session.topic

        question = await self.rag.pick_unseen(user_id, category, session.difficulty, topic)
        if question is not None:
            return question, "pool"
        question = await self.rag.generate_question(
            user_id, category, session.difficulty, topic, session.use_web_search
        )
        return question, "generated"

    async def finish(self, session: MockSession) -> MockReport:
        if session.status == "finished" and session.report_json:
            return MockReport.model_validate(session.report_json)

        ids = list(session.question_ids or [])
        by_id = {}
        if ids:
            rows = await self.db.scalars(select(Question).where(Question.id.in_(ids)))
            by_id = {q.id: q for q in rows.all()}
        questions = [by_id[i] for i in ids if i in by_id]
        attempts = list((await self.db.scalars(select(Attempt).where(Attempt.mock_session_id == session.id))).all())

        now = datetime.now(UTC)
        report = build_report(session, questions, attempts, now)
        if getattr(session, "proctored", False):
            report.integrity = await integrity_for(self.db, session.id)
        session.status = "finished"
        session.finished_at = now
        session.report_json = report.model_dump(mode="json")
        await self.db.commit()
        return report
