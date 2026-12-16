import uuid
from typing import Any

from sqlalchemy import CheckConstraint, ForeignKey, Index, Integer, String, Text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, CreatedAtMixin


class Attempt(CreatedAtMixin, Base):
    __tablename__ = "attempts"
    __table_args__ = (
        CheckConstraint("answer_mode IN ('text', 'audio')", name="answer_mode"),
        CheckConstraint("score IS NULL OR score BETWEEN 0 AND 10", name="score_range"),
        CheckConstraint(
            "communication_score IS NULL OR communication_score BETWEEN 0 AND 10",
            name="communication_score_range",
        ),
        Index("ix_attempts_user_created", "user_id", "created_at"),
        Index("ix_attempts_user_question", "user_id", "question_id"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    question_id: Mapped[int] = mapped_column(
        ForeignKey("questions.id", ondelete="CASCADE"), nullable=False
    )
    mock_session_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("mock_sessions.id", ondelete="SET NULL")
    )
    answer_mode: Mapped[str] = mapped_column(String(10), nullable=False)
    user_answer: Mapped[str | None] = mapped_column(Text)
    transcript: Mapped[str | None] = mapped_column(Text)
    audio_url: Mapped[str | None] = mapped_column(String(500))
    score: Mapped[int | None] = mapped_column(Integer)
    communication_score: Mapped[int | None] = mapped_column(Integer)
    feedback_json: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    duration_sec: Mapped[int | None] = mapped_column(Integer)
