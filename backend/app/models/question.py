from typing import Any

from pgvector.sqlalchemy import Vector
from sqlalchemy import (
    Boolean,
    CheckConstraint,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
)
from sqlalchemy import text as sql_text
from sqlalchemy.dialects.postgresql import ARRAY, JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, CreatedAtMixin

EMBEDDING_DIM = 1536  # text-embedding-3-small; changing it needs a migration


class Category(Base):
    __tablename__ = "categories"

    id: Mapped[int] = mapped_column(primary_key=True)
    slug: Mapped[str] = mapped_column(String(50), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    description: Mapped[str | None] = mapped_column(Text)
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, server_default=sql_text("0"))
    # Internal categories (mixed-stack and resume mocks) are not shown in the category list.
    is_listed: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=sql_text("true"))


class Question(CreatedAtMixin, Base):
    __tablename__ = "questions"
    __table_args__ = (
        CheckConstraint("difficulty IN ('easy', 'medium', 'hard')", name="difficulty"),
        Index("ix_questions_category_difficulty", "category_id", "difficulty"),
        Index("ix_questions_tags_gin", "tags", postgresql_using="gin"),
        # Exact-duplicate guard; near-duplicates are caught by vector similarity.
        Index(
            "uq_questions_category_text_md5",
            "category_id",
            sql_text("md5(lower(text))"),
            unique=True,
        ),
        # HNSW works on empty tables (unlike ivfflat, which needs data at build time).
        Index(
            "ix_questions_embedding_hnsw",
            "embedding",
            postgresql_using="hnsw",
            postgresql_ops={"embedding": "vector_cosine_ops"},
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    category_id: Mapped[int] = mapped_column(
        ForeignKey("categories.id", ondelete="RESTRICT"), nullable=False
    )
    difficulty: Mapped[str] = mapped_column(String(10), nullable=False)
    topic: Mapped[str] = mapped_column(String(100), nullable=False)
    text: Mapped[str] = mapped_column(Text, nullable=False)
    # Set for personal questions (generated from a user's resume): only that user may see them,
    # and they never enter the shared pool.
    owner_user_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    reference_answer: Mapped[str] = mapped_column(Text, nullable=False)
    rubric_points: Mapped[list[Any]] = mapped_column(
        JSONB, nullable=False, server_default=sql_text("'[]'::jsonb")
    )
    expected_keywords: Mapped[list[str]] = mapped_column(
        ARRAY(String), nullable=False, server_default=sql_text("'{}'")
    )
    tags: Mapped[list[str]] = mapped_column(
        ARRAY(String), nullable=False, server_default=sql_text("'{}'")
    )
    estimated_time_sec: Mapped[int] = mapped_column(
        Integer, nullable=False, server_default=sql_text("120")
    )
    follow_up_question: Mapped[str | None] = mapped_column(Text)
    # Nullable: AI-generated questions are embedded in a background task after the response.
    embedding: Mapped[list[float] | None] = mapped_column(Vector(EMBEDDING_DIM))
    is_ai_generated: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default=sql_text("false")
    )
    # Lets admins hide bad questions (e.g. reported by users) without deleting attempts.
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=sql_text("true"))
    source: Mapped[str | None] = mapped_column(String(500))

    def visible_to(self, user_id: int) -> bool:
        """Shared questions are visible to everyone; personal ones only to their owner."""
        return self.owner_user_id is None or self.owner_user_id == user_id


class Document(CreatedAtMixin, Base):
    """Long-form RAG context (notes, articles), chunked ~500 tokens with 50 overlap."""

    __tablename__ = "documents"
    __table_args__ = (
        Index("ix_documents_topic", "topic"),
        Index(
            "ix_documents_embedding_hnsw",
            "embedding",
            postgresql_using="hnsw",
            postgresql_ops={"embedding": "vector_cosine_ops"},
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    source: Mapped[str | None] = mapped_column(String(500))
    topic: Mapped[str | None] = mapped_column(String(100))
    chunk_index: Mapped[int] = mapped_column(Integer, nullable=False, server_default=sql_text("0"))
    content: Mapped[str] = mapped_column(Text, nullable=False)
    embedding: Mapped[list[float] | None] = mapped_column(Vector(EMBEDDING_DIM))
