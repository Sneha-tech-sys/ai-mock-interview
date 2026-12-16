import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

from app.schemas.proctoring import IntegritySummary
from app.schemas.question import Difficulty, QuestionOut


class StackItem(BaseModel):
    category: str = Field(max_length=50)
    topic: str = Field(min_length=1, max_length=100)


class MockStartRequest(BaseModel):
    """mode "category": one category (and optional topic).
    mode "stack": questions rotate through `stack` (the technologies the user picked).
    mode "resume": questions about the user's own resume."""

    mode: Literal["category", "stack", "resume"] = "category"
    category: str | None = None
    stack: list[StackItem] = Field(default_factory=list, max_length=20)
    difficulty: Difficulty
    num_questions: int = Field(default=5, ge=3, le=10)
    topic: str | None = Field(default=None, max_length=100)
    use_web_search: bool = False
    proctored: bool = False


class MockNextRequest(BaseModel):
    index: int = Field(ge=0, description="0-based position of the question in the session")


class MockQuestion(BaseModel):
    session_id: uuid.UUID
    index: int
    total: int
    origin: Literal["pool", "generated"]
    question: QuestionOut
    proctored: bool = False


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
    integrity: IntegritySummary | None = None  # proctored interviews only


class MockSessionOut(BaseModel):
    id: uuid.UUID
    mode: Literal["category", "stack", "resume"] = "category"
    category: str
    category_name: str
    difficulty: Difficulty
    status: Literal["in_progress", "finished", "abandoned"]
    num_questions: int
    questions_served: int
    proctored: bool = False
    started_at: datetime
    finished_at: datetime | None
    report: MockReport | None


class MockSessionSummary(BaseModel):
    id: uuid.UUID
    mode: Literal["category", "stack", "resume"] = "category"
    category: str
    category_name: str
    difficulty: Difficulty
    status: Literal["in_progress", "finished", "abandoned"]
    num_questions: int
    overall_score: float | None
    started_at: datetime
