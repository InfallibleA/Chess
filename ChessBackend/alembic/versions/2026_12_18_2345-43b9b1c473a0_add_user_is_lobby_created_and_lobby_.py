"""add user is_lobby_created and lobby creator fk

Revision ID: 43b9b1c473a0
Revises: 20bd5c6c4eff
Create Date: 2026-12-18 23:45:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "43b9b1c473a0"
down_revision: str | Sequence[str] | None = "20bd5c6c4eff"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Add users.is_lobby_created and FK/index on lobbies.creator_id."""
    op.add_column(
        "users",
        sa.Column("is_lobby_created", sa.Boolean(), server_default=sa.text("false"), nullable=False),
    )
    op.create_foreign_key(
        "fk_lobbies_creator_id_users",
        "lobbies",
        "users",
        ["creator_id"],
        ["id"],
    )
    op.create_index(op.f("ix_lobbies_creator_id"), "lobbies", ["creator_id"], unique=False)


def downgrade() -> None:
    """Remove FK/index on lobbies.creator_id and users.is_lobby_created."""
    op.drop_index(op.f("ix_lobbies_creator_id"), table_name="lobbies")
    op.drop_constraint("fk_lobbies_creator_id_users", "lobbies", type_="foreignkey")
    op.drop_column("users", "is_lobby_created")
