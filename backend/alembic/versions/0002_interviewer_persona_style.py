"""interviewer persona + interview style

Revision ID: 0002
Revises: 0001
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0002"
down_revision: str | None = "0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    for table in ("question_sets", "interviews"):
        # server_default backfills existing rows; batch mode keeps SQLite happy.
        with op.batch_alter_table(table) as batch:
            batch.add_column(sa.Column("persona", sa.String(32), nullable=False,
                                       server_default="backend_architect"))
            batch.add_column(sa.Column("style", sa.String(32), nullable=False,
                                       server_default="standard"))


def downgrade() -> None:
    for table in ("interviews", "question_sets"):
        with op.batch_alter_table(table) as batch:
            batch.drop_column("style")
            batch.drop_column("persona")
