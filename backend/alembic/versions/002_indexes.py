"""Indexes: HNSW vector indexes, lookup indexes, duplicate-question guard.

HNSW instead of ivfflat: ivfflat computes its clusters from rows present at build
time, so building it on an empty table (as a migration does) gives poor recall.
HNSW has no such requirement.

Revision ID: 002
Revises: 001
Create Date: 2026-12-16
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "002"
down_revision: str | None = "001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # Vector similarity (cosine distance: `embedding <=> :query`)
    op.create_index(
        "ix_questions_embedding_hnsw",
        "questions",
        ["embedding"],
        postgresql_using="hnsw",
        postgresql_ops={"embedding": "vector_cosine_ops"},
    )
    op.create_index(
        "ix_documents_embedding_hnsw",
        "documents",
        ["embedding"],
        postgresql_using="hnsw",
        postgresql_ops={"embedding": "vector_cosine_ops"},
    )

    # Question lookups
    op.create_index("ix_questions_category_difficulty", "questions", ["category_id", "difficulty"])
    op.create_index("ix_questions_tags_gin", "questions", ["tags"], postgresql_using="gin")
    # Exact duplicates (case-insensitive) within a category are rejected by the DB.
    op.create_index(
        "uq_questions_category_text_md5",
        "questions",
        ["category_id", sa.text("md5(lower(text))")],
        unique=True,
    )

    op.create_index("ix_documents_topic", "documents", ["topic"])

    # History / "already seen" lookups
    op.create_index("ix_attempts_user_created", "attempts", ["user_id", "created_at"])
    op.create_index("ix_attempts_user_question", "attempts", ["user_id", "question_id"])
    op.create_index("ix_mock_sessions_user_started", "mock_sessions", ["user_id", "started_at"])


def downgrade() -> None:
    for name, table in [
        ("ix_mock_sessions_user_started", "mock_sessions"),
        ("ix_attempts_user_question", "attempts"),
        ("ix_attempts_user_created", "attempts"),
        ("ix_documents_topic", "documents"),
        ("uq_questions_category_text_md5", "questions"),
        ("ix_questions_tags_gin", "questions"),
        ("ix_questions_category_difficulty", "questions"),
        ("ix_documents_embedding_hnsw", "documents"),
        ("ix_questions_embedding_hnsw", "questions"),
    ]:
        op.drop_index(name, table_name=table)
