"""add_explain_feedback

Revision ID: 0005
Revises: 0004
Create Date: 2026-12-02 22:00:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy import inspect

from alembic import op

revision: str = "0005"
down_revision: str | None = "0004"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    bind = op.get_bind()
    if "explain_feedback" in inspect(bind).get_table_names():
        return
    op.create_table(
        "explain_feedback",
        sa.Column("id", sa.String(), primary_key=True),
        sa.Column("created_at", sa.String(), nullable=False),
        sa.Column("dashboard_id", sa.String(), nullable=True),
        sa.Column("chart_id", sa.String(), nullable=True),
        sa.Column("engine_version", sa.String(), nullable=True),
        sa.Column("verdict", sa.String(), nullable=False),
        sa.Column("note", sa.Text(), nullable=True),
        sa.Column("evidence_json", sa.Text(), nullable=False),
    )


def downgrade() -> None:
    bind = op.get_bind()
    if "explain_feedback" in inspect(bind).get_table_names():
        op.drop_table("explain_feedback")
