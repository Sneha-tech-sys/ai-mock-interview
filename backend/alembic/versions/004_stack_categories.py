"""Stacks and resumes: new categories, personal (resume) questions, stack/resume mock modes.

Revision ID: 004
Revises: 003
"""

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision = "004"
down_revision = "003"
branch_labels = None
depends_on = None

NEW = [
    # slug, name, description, sort_order, is_listed
    ("frontend", "Frontend", "React, Redux, Zustand, Next.js, HTML, CSS, Tailwind.", 5, True),
    ("backend", "Backend", "Node.js, Express, FastAPI, Django, REST, auth, GraphQL.", 6, True),
    ("databases", "Databases", "PostgreSQL, SQLite, MongoDB, Redis, SQL, indexing, ORMs.", 7, True),
    ("devops", "DevOps & Production", "Docker, Kubernetes, CI/CD, Git, Linux, AWS, monitoring.", 8, True),
    ("mixed", "My stack", "Questions across the technologies you picked.", 100, False),
    ("resume", "From your resume", "Questions about your own projects and skills.", 101, False),
]


def upgrade() -> None:
    op.add_column(
        "categories", sa.Column("is_listed", sa.Boolean(), server_default=sa.text("true"), nullable=False)
    )
    categories = sa.table(
        "categories",
        sa.column("slug", sa.String),
        sa.column("name", sa.String),
        sa.column("description", sa.Text),
        sa.column("sort_order", sa.Integer),
        sa.column("is_listed", sa.Boolean),
    )
    op.bulk_insert(
        categories,
        [{"slug": s, "name": n, "description": d, "sort_order": o, "is_listed": v} for s, n, d, o, v in NEW],
    )
    op.execute("UPDATE categories SET sort_order = 9 WHERE slug = 'hr'")  # HR after the stacks

    op.add_column("questions", sa.Column("owner_user_id", sa.Integer(), nullable=True))
    op.create_foreign_key(
        op.f("fk_questions_owner_user_id_users"), "questions", "users", ["owner_user_id"], ["id"], ondelete="CASCADE"
    )
    op.create_index(op.f("ix_questions_owner_user_id"), "questions", ["owner_user_id"])

    op.add_column(
        "mock_sessions", sa.Column("mode", sa.String(20), server_default=sa.text("'category'"), nullable=False)
    )
    op.add_column("mock_sessions", sa.Column("plan_json", postgresql.JSONB(), nullable=True))
    op.create_check_constraint(
        op.f("ck_mock_sessions_mode"), "mock_sessions", "mode IN ('category', 'stack', 'resume')"
    )

    op.create_table(
        "resumes",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("filename", sa.String(255), nullable=False),
        sa.Column("text", sa.Text(), nullable=False),
        sa.Column("profile_json", postgresql.JSONB(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], name=op.f("fk_resumes_user_id_users"), ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_resumes")),
        sa.UniqueConstraint("user_id", name=op.f("uq_resumes_user_id")),
    )


def downgrade() -> None:
    op.drop_table("resumes")
    op.drop_constraint(op.f("ck_mock_sessions_mode"), "mock_sessions", type_="check")
    op.drop_column("mock_sessions", "plan_json")
    op.drop_column("mock_sessions", "mode")

    slugs = ", ".join(f"'{row[0]}'" for row in NEW)
    in_new = f"SELECT id FROM categories WHERE slug IN ({slugs})"
    # Rows in the new categories go first (foreign keys).
    op.execute(f"DELETE FROM attempts WHERE question_id IN (SELECT id FROM questions WHERE category_id IN ({in_new}))")
    op.execute(f"DELETE FROM mock_sessions WHERE category_id IN ({in_new})")
    op.execute(f"DELETE FROM questions WHERE category_id IN ({in_new})")
    op.execute(f"DELETE FROM categories WHERE slug IN ({slugs})")
    op.execute("UPDATE categories SET sort_order = 4 WHERE slug = 'hr'")

    op.drop_index(op.f("ix_questions_owner_user_id"), table_name="questions")
    op.drop_constraint(op.f("fk_questions_owner_user_id_users"), "questions", type_="foreignkey")
    op.drop_column("questions", "owner_user_id")
    op.drop_column("categories", "is_listed")
