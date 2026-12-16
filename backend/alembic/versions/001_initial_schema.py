"""Initial schema: pgvector extension, all tables, default categories.

The vector extension is enabled HERE (not in a later migration) because the
questions/documents tables have vector columns and need it to exist first.

Revision ID: 001
Revises:
Create Date: 2026-12-16
"""

from collections.abc import Sequence

import sqlalchemy as sa
from pgvector.sqlalchemy import Vector
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "001"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

EMBEDDING_DIM = 1536


def _created_at() -> sa.Column:
    return sa.Column(
        "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
    )


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS vector")

    op.create_table(
        "users",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("email", sa.String(255), nullable=False),
        sa.Column("hashed_password", sa.String(255), nullable=False),
        sa.Column("full_name", sa.String(120)),
        sa.Column("role", sa.String(20), nullable=False, server_default=sa.text("'user'")),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        _created_at(),
        sa.PrimaryKeyConstraint("id", name="pk_users"),
        sa.UniqueConstraint("email", name="uq_users_email"),
        sa.CheckConstraint("role IN ('user', 'admin')", name=op.f("ck_users_role")),
    )

    categories = op.create_table(
        "categories",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("slug", sa.String(50), nullable=False),
        sa.Column("name", sa.String(100), nullable=False),
        sa.Column("description", sa.Text()),
        sa.Column("sort_order", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.PrimaryKeyConstraint("id", name="pk_categories"),
        sa.UniqueConstraint("slug", name="uq_categories_slug"),
    )

    op.create_table(
        "questions",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("category_id", sa.Integer(), nullable=False),
        sa.Column("difficulty", sa.String(10), nullable=False),
        sa.Column("topic", sa.String(100), nullable=False),
        sa.Column("text", sa.Text(), nullable=False),
        sa.Column("reference_answer", sa.Text(), nullable=False),
        sa.Column(
            "rubric_points",
            postgresql.JSONB(),
            nullable=False,
            server_default=sa.text("'[]'::jsonb"),
        ),
        sa.Column(
            "expected_keywords",
            postgresql.ARRAY(sa.String()),
            nullable=False,
            server_default=sa.text("'{}'"),
        ),
        sa.Column(
            "tags", postgresql.ARRAY(sa.String()), nullable=False, server_default=sa.text("'{}'")
        ),
        sa.Column(
            "estimated_time_sec", sa.Integer(), nullable=False, server_default=sa.text("120")
        ),
        sa.Column("follow_up_question", sa.Text()),
        sa.Column("embedding", Vector(EMBEDDING_DIM)),
        sa.Column(
            "is_ai_generated", sa.Boolean(), nullable=False, server_default=sa.text("false")
        ),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("source", sa.String(500)),
        _created_at(),
        sa.PrimaryKeyConstraint("id", name="pk_questions"),
        sa.ForeignKeyConstraint(
            ["category_id"],
            ["categories.id"],
            name="fk_questions_category_id_categories",
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint(
            "difficulty IN ('easy', 'medium', 'hard')", name=op.f("ck_questions_difficulty")
        ),
    )

    op.create_table(
        "documents",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("title", sa.String(255), nullable=False),
        sa.Column("source", sa.String(500)),
        sa.Column("topic", sa.String(100)),
        sa.Column("chunk_index", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("embedding", Vector(EMBEDDING_DIM)),
        _created_at(),
        sa.PrimaryKeyConstraint("id", name="pk_documents"),
    )

    op.create_table(
        "mock_sessions",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("category_id", sa.Integer(), nullable=False),
        sa.Column("difficulty", sa.String(10), nullable=False),
        sa.Column(
            "status", sa.String(20), nullable=False, server_default=sa.text("'in_progress'")
        ),
        sa.Column(
            "question_ids",
            postgresql.ARRAY(sa.Integer()),
            nullable=False,
            server_default=sa.text("'{}'"),
        ),
        sa.Column("report_json", postgresql.JSONB()),
        sa.Column(
            "started_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column("finished_at", sa.DateTime(timezone=True)),
        sa.PrimaryKeyConstraint("id", name="pk_mock_sessions"),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name="fk_mock_sessions_user_id_users", ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["category_id"],
            ["categories.id"],
            name="fk_mock_sessions_category_id_categories",
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint(
            "difficulty IN ('easy', 'medium', 'hard')", name=op.f("ck_mock_sessions_difficulty")
        ),
        sa.CheckConstraint(
            "status IN ('in_progress', 'finished', 'abandoned')", name=op.f("ck_mock_sessions_status")
        ),
    )

    op.create_table(
        "attempts",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("question_id", sa.Integer(), nullable=False),
        sa.Column("mock_session_id", postgresql.UUID(as_uuid=True)),
        sa.Column("answer_mode", sa.String(10), nullable=False),
        sa.Column("user_answer", sa.Text()),
        sa.Column("transcript", sa.Text()),
        sa.Column("audio_url", sa.String(500)),
        sa.Column("score", sa.Integer()),
        sa.Column("communication_score", sa.Integer()),
        sa.Column("feedback_json", postgresql.JSONB()),
        sa.Column("duration_sec", sa.Integer()),
        _created_at(),
        sa.PrimaryKeyConstraint("id", name="pk_attempts"),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name="fk_attempts_user_id_users", ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["question_id"],
            ["questions.id"],
            name="fk_attempts_question_id_questions",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["mock_session_id"],
            ["mock_sessions.id"],
            name="fk_attempts_mock_session_id_mock_sessions",
            ondelete="SET NULL",
        ),
        sa.CheckConstraint("answer_mode IN ('text', 'audio')", name=op.f("ck_attempts_answer_mode")),
        sa.CheckConstraint(
            "score IS NULL OR score BETWEEN 0 AND 10", name=op.f("ck_attempts_score_range")
        ),
        sa.CheckConstraint(
            "communication_score IS NULL OR communication_score BETWEEN 0 AND 10",
            name=op.f("ck_attempts_communication_score_range"),
        ),
    )

    op.create_table(
        "notes",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("topic", sa.String(100), nullable=False),
        sa.Column("title", sa.String(255), nullable=False),
        sa.Column("content_md", sa.Text(), nullable=False),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.PrimaryKeyConstraint("id", name="pk_notes"),
        sa.UniqueConstraint("topic", name="uq_notes_topic"),
    )

    op.bulk_insert(
        categories,
        [
            {
                "slug": "languages",
                "name": "Programming Languages",
                "description": "Python, JavaScript, Java, C++ and more.",
                "sort_order": 1,
            },
            {
                "slug": "cs-fundamentals",
                "name": "CS Fundamentals",
                "description": "DSA, OS, DBMS, Computer Networks, OOP.",
                "sort_order": 2,
            },
            {
                "slug": "system-design",
                "name": "System Design",
                "description": "Scalability, caching, databases, distributed systems.",
                "sort_order": 3,
            },
            {
                "slug": "hr",
                "name": "HR & Behavioral",
                "description": "Behavioral, situational and culture-fit questions.",
                "sort_order": 4,
            },
        ],
    )


def downgrade() -> None:
    for table in ("notes", "attempts", "mock_sessions", "documents", "questions", "categories", "users"):
        op.drop_table(table)
    # The extension is left installed; other databases objects may use it.
