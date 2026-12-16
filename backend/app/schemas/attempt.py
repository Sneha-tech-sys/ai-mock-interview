from datetime import datetime
from typing import Literal

from pydantic import BaseModel

from app.schemas.ai import Correction, RubricCheck
from app.schemas.question import Difficulty


class SpeechStats(BaseModel):
    word_count: int
    words_per_minute: float | None
    filler_words: dict[str, int]
    filler_count: int


class AttemptResult(BaseModel):
    """Score card shown right after answering. The reference answer is revealed here."""

    attempt_id: int
    question_id: int
    question_text: str
    answer_mode: Literal["text", "audio"]
    user_answer: str | None
    transcript: str | None
    audio_url: str | None = None

    score: int
    communication_score: int
    confidence_level: Literal["low", "medium", "high"]
    rubric_coverage: list[RubricCheck]
    incorrect_statements: list[str]
    correct_answer: str
    simple_explanation: str
    missing_points: list[str]
    improvement_tips: list[str]
    improved_answer: str = ""
    corrections: list[Correction] = []

    reference_answer: str
    follow_up_question: str | None
    speech_stats: SpeechStats | None
    next_difficulty: Difficulty
    remaining_evals_today: int | None = None
    created_at: datetime


class AttemptSummary(BaseModel):
    id: int
    question_id: int
    question_text: str
    category: str
    topic: str
    difficulty: Difficulty
    answer_mode: Literal["text", "audio"]
    score: int | None
    communication_score: int | None
    created_at: datetime
