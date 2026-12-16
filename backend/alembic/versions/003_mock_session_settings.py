"""Mock session settings: question count, topic, web search flag.

Questions are now added to a session one at a time, so the session must remember
how many it should have and how to pick them.

Revision ID: 003
Revises: 002
Create Date: 2026-12-16
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "003"
down_revision: str | None = "002"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "mock_sessions",
        sa.Column("num_questions", sa.Integer(), nullable=False, server_default=sa.text("5")),
    )
    op.add_column("mock_sessions", sa.Column("topic", sa.String(100)))
    op.add_column(
        "mock_sessions",
        sa.Column("use_web_search", sa.Boolean(), nullable=False, server_default=sa.text("false")),
    )
    op.create_check_constraint(
        op.f("ck_mock_sessions_num_questions"), "mock_sessions", "num_questions BETWEEN 1 AND 20"
    )


def downgrade() -> None:
    op.drop_constraint(op.f("ck_mock_sessions_num_questions"), "mock_sessions", type_="check")
    op.drop_column("mock_sessions", "use_web_search")
    op.drop_column("mock_sessions", "topic")
    op.drop_column("mock_sessions", "num_questions")
