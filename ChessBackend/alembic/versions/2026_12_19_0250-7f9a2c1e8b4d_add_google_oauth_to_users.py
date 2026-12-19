"""add google oauth fields to users

Revision ID: 7f9a2c1e8b4d
Revises: 43b9b1c473a0
Create Date: 2026-12-19 02:50:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "7f9a2c1e8b4d"
down_revision: str | Sequence[str] | None = "43b9b1c473a0"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Make users.password_hash nullable and add google_sub and email columns."""
    op.alter_column("users", "password_hash", existing_type=sa.String(length=255), nullable=True)
    op.add_column("users", sa.Column("google_sub", sa.String(length=255), nullable=True))
    op.add_column("users", sa.Column("email", sa.String(length=320), nullable=True))
    op.create_unique_constraint("uq_users_google_sub", "users", ["google_sub"])
    op.create_unique_constraint("uq_users_email", "users", ["email"])


def downgrade() -> None:
    """Drop Google OAuth columns and restore non-null users.password_hash."""
    op.drop_constraint("uq_users_email", "users", type_="unique")
    op.drop_constraint("uq_users_google_sub", "users", type_="unique")
    op.drop_column("users", "email")
    op.drop_column("users", "google_sub")
    op.alter_column("users", "password_hash", existing_type=sa.String(length=255), nullable=False)
