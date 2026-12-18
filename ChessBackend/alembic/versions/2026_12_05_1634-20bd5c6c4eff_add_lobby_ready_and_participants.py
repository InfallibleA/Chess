"""add lobby ready and participants

Revision ID: 20bd5c6c4eff
Revises: 272059b45a90
Create Date: 2026-12-05 16:34:45.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "20bd5c6c4eff"
down_revision: str | Sequence[str] | None = "272059b45a90"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Add white_ready/black_ready columns to lobbies and create lobby_participants table."""
    op.add_column(
        "lobbies",
        sa.Column("white_ready", sa.Boolean(), server_default=sa.text("false"), nullable=False),
    )
    op.add_column(
        "lobbies",
        sa.Column("black_ready", sa.Boolean(), server_default=sa.text("false"), nullable=False),
    )

    op.create_table(
        "lobby_participants",
        sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("lobby_id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("creator_id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.TIMESTAMP(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.TIMESTAMP(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["lobby_id"], ["lobbies.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("lobby_id", "user_id", name="uq_lobby_participants_lobby_user"),
    )
    op.create_index(op.f("ix_lobby_participants_lobby_id"), "lobby_participants", ["lobby_id"], unique=False)
    op.create_index(op.f("ix_lobby_participants_user_id"), "lobby_participants", ["user_id"], unique=False)


def downgrade() -> None:
    """Drop lobby_participants table and readiness columns from lobbies."""
    op.drop_index(op.f("ix_lobby_participants_user_id"), table_name="lobby_participants")
    op.drop_index(op.f("ix_lobby_participants_lobby_id"), table_name="lobby_participants")
    op.drop_table("lobby_participants")

    op.drop_column("lobbies", "black_ready")
    op.drop_column("lobbies", "white_ready")
