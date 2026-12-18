"""add figures lobbies moves

Revision ID: 272059b45a90
Revises: 385332cdefda
Create Date: 2026-12-04 17:44:20.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = "272059b45a90"
down_revision: str | Sequence[str] | None = "385332cdefda"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

STARTING_FEN = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1"
ROOT_USER_ID = "99999999-9999-9999-9999-999999999999"

chess_color_enum = postgresql.ENUM("white", "black", name="chess_color", create_type=False)
lobby_status_enum = postgresql.ENUM("waiting", "active", "finished", name="lobby_status", create_type=False)
move_type_enum = postgresql.ENUM(
    "normal",
    "capture",
    "castling_kingside",
    "castling_queenside",
    "en_passant",
    "promotion",
    "capture_promotion",
    name="move_type",
    create_type=False,
)

FIGURES_SEED = [
    {"name": name, "color": color, "creator_id": ROOT_USER_ID}
    for color in ("white", "black")
    for name in ("king", "queen", "rook", "bishop", "knight", "pawn")
]


def upgrade() -> None:
    """Upgrade schema and seed figures reference table."""
    bind = op.get_bind()
    chess_color_enum.create(bind, checkfirst=True)
    lobby_status_enum.create(bind, checkfirst=True)
    move_type_enum.create(bind, checkfirst=True)

    figures_table = op.create_table(
        "figures",
        sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("name", sa.String(length=32), nullable=False),
        sa.Column("color", chess_color_enum, nullable=False),
        sa.Column("creator_id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.TIMESTAMP(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.TIMESTAMP(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("name", "color", name="uq_figures_name_color"),
    )

    op.bulk_insert(figures_table, FIGURES_SEED)

    op.create_table(
        "lobbies",
        sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("status", lobby_status_enum, server_default="waiting", nullable=False),
        sa.Column("player_white_id", sa.Uuid(), nullable=True),
        sa.Column("player_black_id", sa.Uuid(), nullable=True),
        sa.Column("fen", sa.String(length=255), server_default=STARTING_FEN, nullable=False),
        sa.Column("turn", chess_color_enum, server_default="white", nullable=False),
        sa.Column("result", sa.String(length=16), nullable=True),
        sa.Column("creator_id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.TIMESTAMP(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.TIMESTAMP(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["player_white_id"], ["users.id"]),
        sa.ForeignKeyConstraint(["player_black_id"], ["users.id"]),
        sa.PrimaryKeyConstraint("id"),
    )

    op.create_table(
        "moves",
        sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("lobby_id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("figure_id", sa.Uuid(), nullable=False),
        sa.Column("from_square", sa.String(length=2), nullable=False),
        sa.Column("to_square", sa.String(length=2), nullable=False),
        sa.Column("move_type", move_type_enum, nullable=False),
        sa.Column("promotion_piece", sa.String(length=16), nullable=True),
        sa.Column("fen_before", sa.String(length=255), nullable=False),
        sa.Column("fen_after", sa.String(length=255), nullable=False),
        sa.Column("is_check", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("is_checkmate", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("creator_id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.TIMESTAMP(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.TIMESTAMP(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["figure_id"], ["figures.id"]),
        sa.ForeignKeyConstraint(["lobby_id"], ["lobbies.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_moves_lobby_id"), "moves", ["lobby_id"], unique=False)


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_index(op.f("ix_moves_lobby_id"), table_name="moves")
    op.drop_table("moves")
    op.drop_table("lobbies")
    op.drop_table("figures")

    bind = op.get_bind()
    move_type_enum.drop(bind, checkfirst=True)
    lobby_status_enum.drop(bind, checkfirst=True)
    chess_color_enum.drop(bind, checkfirst=True)
