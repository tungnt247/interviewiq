"""appearance: presets, background images, interview appearance snapshots

Revision ID: 0003
Revises: 0002
"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "0003"
down_revision: str | None = "0002"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

JSONType = sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), "postgresql")


def upgrade() -> None:
    op.create_table(
        "appearance_presets",
        sa.Column("user_id", sa.String(36), nullable=False),
        sa.Column("target", sa.String(16), nullable=False),
        sa.Column("name", sa.String(60), nullable=False),
        sa.Column("persona", sa.String(32), nullable=True),
        sa.Column("is_default", sa.Boolean(), nullable=False),
        sa.Column("config", JSONType, nullable=False),
        sa.Column("id", sa.String(36), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_appearance_presets_user_id"), "appearance_presets", ["user_id"])
    op.create_index(op.f("ix_appearance_presets_created_at"), "appearance_presets",
                    ["created_at"])
    op.create_index("ix_presets_user_target", "appearance_presets", ["user_id", "target"])

    op.create_table(
        "background_images",
        sa.Column("user_id", sa.String(36), nullable=False),
        sa.Column("storage_key", sa.String(500), nullable=False),
        sa.Column("content_type", sa.String(50), nullable=False),
        sa.Column("size_bytes", sa.Integer(), nullable=False),
        sa.Column("width", sa.Integer(), nullable=False),
        sa.Column("height", sa.Integer(), nullable=False),
        sa.Column("id", sa.String(36), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_background_images_user_id"), "background_images", ["user_id"])
    op.create_index(op.f("ix_background_images_created_at"), "background_images",
                    ["created_at"])

    with op.batch_alter_table("interviews") as batch:
        batch.add_column(sa.Column("interviewer_appearance", JSONType, nullable=True))
        batch.add_column(sa.Column("candidate_appearance", JSONType, nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("interviews") as batch:
        batch.drop_column("candidate_appearance")
        batch.drop_column("interviewer_appearance")
    op.drop_table("background_images")
    op.drop_table("appearance_presets")
