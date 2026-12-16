from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class SeedQuestion(BaseModel):
    """One question in a question-bank JSON file (data/question_bank/*.json or admin upload)."""

    topic: str = Field(min_length=1, max_length=100)
    difficulty: Literal["easy", "medium", "hard"]
    text: str = Field(min_length=10)
    reference_answer: str = Field(min_length=20)
    rubric_points: list[str] = Field(min_length=1)
    expected_keywords: list[str] = Field(default_factory=list)
    tags: list[str] = Field(default_factory=list)
    estimated_time_sec: int = Field(default=120, ge=30, le=900)
    follow_up_question: str | None = None


class SeedFile(BaseModel):
    category: str
    questions: list[SeedQuestion]


class IngestFileResult(BaseModel):
    filename: str
    status: Literal["ok", "error"]
    chunks: int = 0
    questions_added: int = 0
    questions_skipped: int = 0
    error: str | None = None


class CollectRequest(BaseModel):
    category: str
    topic: str = Field(min_length=1, max_length=100)
    per_topic: int = Field(default=5, ge=1, le=10)
    dry_run: bool = False


class CollectResponse(BaseModel):
    searches: int
    found: int
    added: int
    duplicates: int
    failed: int
    dry_run: bool


class QuestionStatusUpdate(BaseModel):
    is_active: bool


class NoteSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    topic: str
    title: str
    updated_at: datetime


class NoteOut(NoteSummary):
    content_md: str
