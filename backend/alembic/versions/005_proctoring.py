"""Proctored mock interviews: a flag on the session and a table of integrity events.

Revision ID: 005
Revises: 004
Create Date: 2026-12-17
"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "005"
down_revision: str | None = "004"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "mock_sessions",
        sa.Column("proctored", sa.Boolean(), nullable=False, server_default=sa.text("false")),
    )
    op.create_table(
        "proctor_events",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("session_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("type", sa.String(40), nullable=False),
        sa.Column("question_index", sa.Integer(), nullable=True),
        sa.Column("duration_ms", sa.Integer(), nullable=True),
        sa.Column("detail", sa.String(200), nullable=True),
        sa.Column("client_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("received_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(
            ["session_id"], ["mock_sessions.id"], name=op.f("fk_proctor_events_session_id_mock_sessions"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name=op.f("fk_proctor_events_user_id_users"), ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_proctor_events")),
    )
    op.create_index("ix_proctor_events_session_type", "proctor_events", ["session_id", "type"])


def downgrade() -> None:
    op.drop_index("ix_proctor_events_session_type", table_name="proctor_events")
    op.drop_table("proctor_events")
    op.drop_column("mock_sessions", "proctored")
