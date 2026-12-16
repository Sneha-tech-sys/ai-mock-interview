"""Schemas the AI must return. Every model response is validated against these."""

from typing import Literal

from pydantic import BaseModel, Field, field_validator


class GeneratedQuestion(BaseModel):
    question: str = Field(min_length=10)
    reference_answer: str = Field(min_length=20)
    rubric_points: list[str] = Field(min_length=2, max_length=8)
    expected_keywords: list[str] = Field(default_factory=list, max_length=15)
    estimated_time_sec: int = Field(ge=30, le=900)
    follow_up_question: str | None = None


class ExtractedQuestion(BaseModel):
    text: str = Field(min_length=10, max_length=500)
    difficulty: Literal["easy", "medium", "hard"]
    source_index: int = Field(ge=0)


class ExtractedQuestions(BaseModel):
    questions: list[ExtractedQuestion] = Field(default_factory=list, max_length=30)


class RubricCheck(BaseModel):
    point: str
    status: Literal["covered", "partial", "missing"]


class Correction(BaseModel):
    said: str = Field(description="What the candidate said that was wrong, briefly quoted or paraphrased")
    correct: str = Field(description="The correct statement")
    why: str = Field(description="One or two simple sentences explaining why")


class AnswerEvaluation(BaseModel):
    rubric_coverage: list[RubricCheck] = Field(default_factory=list)
    incorrect_statements: list[str] = Field(default_factory=list)
    score: int = Field(ge=0, le=10)
    correct_answer: str
    simple_explanation: str = Field(description="Beginner English, max 120 words")
    missing_points: list[str] = Field(default_factory=list)
    improved_answer: str = Field(
        default="",
        description="The candidate's own answer, fixed: corrected and completed, in simple English",
    )
    corrections: list[Correction] = Field(default_factory=list)
    improvement_tips: list[str] = Field(default_factory=list)
    communication_score: int = Field(ge=0, le=10)
    confidence_level: Literal["low", "medium", "high"]

    @field_validator("simple_explanation")
    @classmethod
    def cap_words(cls, v: str) -> str:
        # Trim instead of failing the whole evaluation over a slightly long explanation.
        words = v.split()
        return v if len(words) <= 120 else " ".join(words[:120]) + "..."
