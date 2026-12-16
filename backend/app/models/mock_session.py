import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import Boolean, CheckConstraint, DateTime, ForeignKey, Index, Integer, String, func, text
from sqlalchemy.dialects.postgresql import ARRAY, JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class MockSession(Base):
    __tablename__ = "mock_sessions"
    __table_args__ = (
        CheckConstraint("difficulty IN ('easy', 'medium', 'hard')", name="difficulty"),
        CheckConstraint("status IN ('in_progress', 'finished', 'abandoned')", name="status"),
        CheckConstraint("num_questions BETWEEN 1 AND 20", name="num_questions"),
        CheckConstraint("mode IN ('category', 'stack', 'resume')", name="mode"),
        Index("ix_mock_sessions_user_started", "user_id", "started_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    category_id: Mapped[int] = mapped_column(
        ForeignKey("categories.id", ondelete="RESTRICT"), nullable=False
    )
    difficulty: Mapped[str] = mapped_column(String(10), nullable=False)
    status: Mapped[str] = mapped_column(
        String(20), nullable=False, server_default=text("'in_progress'")
    )
    num_questions: Mapped[int] = mapped_column(Integer, nullable=False, server_default=text("5"))
    topic: Mapped[str | None] = mapped_column(String(100))
    use_web_search: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("false"))
    # Proctored: the browser watches camera, mic, focus and full screen and reports events.
    proctored: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("false"))
    mode: Mapped[str] = mapped_column(String(20), nullable=False, server_default=text("'category'"))
    # Stack mode: [{"category": slug, "topic": name}, ...], cycled through question by question.
    plan_json: Mapped[list[dict[str, str]] | None] = mapped_column(JSONB)
    question_ids: Mapped[list[int]] = mapped_column(
        ARRAY(Integer), nullable=False, server_default=text("'{}'")
    )
    report_json: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
