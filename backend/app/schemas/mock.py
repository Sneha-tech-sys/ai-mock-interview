import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

from app.schemas.question import Difficulty, QuestionOut


class MockStartRequest(BaseModel):
    category: str
    difficulty: Difficulty
    num_questions: int = Field(default=5, ge=3, le=10)
    topic: str | None = Field(default=None, max_length=100)
    use_web_search: bool = False


class MockNextRequest(BaseModel):
    index: int = Field(ge=0, description="0-based position of the question in the session")


class MockQuestion(BaseModel):
    session_id: uuid.UUID
    index: int
    total: int
    origin: Literal["pool", "generated"]
    question: QuestionOut


class ReportRow(BaseModel):
    index: int
    question_id: int
    question_text: str
    topic: str
    attempt_id: int | None
    score: int | None
    communication_score: int | None


class MockReport(BaseModel):
    overall_score: float = Field(description="Average over all questions; skipped ones count as 0")
    answered: int
    total: int
    avg_communication: float | None
    duration_sec: int
    verdict: str
    strengths: list[str]
    weak_topics: list[str]
    top_missing_points: list[str]
    next_difficulty: Difficulty
    questions: list[ReportRow]


class MockSessionOut(BaseModel):
    id: uuid.UUID
    category: str
    category_name: str
    difficulty: Difficulty
    status: Literal["in_progress", "finished", "abandoned"]
    num_questions: int
    questions_served: int
    started_at: datetime
    finished_at: datetime | None
    report: MockReport | None


class MockSessionSummary(BaseModel):
    id: uuid.UUID
    category: str
    category_name: str
    difficulty: Difficulty
    status: Literal["in_progress", "finished", "abandoned"]
    num_questions: int
    overall_score: float | None
    started_at: datetime
