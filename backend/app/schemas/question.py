from datetime import datetime
from enum import StrEnum
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class Difficulty(StrEnum):
    easy = "easy"
    medium = "medium"
    hard = "hard"


class CategoryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    slug: str
    name: str
    description: str | None
    topics: list[str] = []


class QuestionOut(BaseModel):
    """What the user sees BEFORE answering: no reference answer or rubric."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    category_id: int
    difficulty: Difficulty
    topic: str
    text: str
    tags: list[str]
    estimated_time_sec: int
    is_ai_generated: bool
    created_at: datetime


class GenerateQuestionRequest(BaseModel):
    category: str = Field(description="Category slug, e.g. 'cs-fundamentals'")
    difficulty: Difficulty
    topic: str | None = Field(default=None, max_length=100)
    use_web_search: bool = False


class QuestionServed(BaseModel):
    question: QuestionOut
    origin: Literal["pool", "generated"]
