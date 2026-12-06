"""메일 인증 코드 (email_codes)

Revision ID: b7e2d4f6a8c1
Revises: a2c4e6f8b0d3
"""

import sqlalchemy as sa
from alembic import op

revision = "b7e2d4f6a8c1"
down_revision = "a2c4e6f8b0d3"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "email_codes",
        sa.Column("email", sa.String(length=254), nullable=False),
        sa.Column("code_hash", sa.String(length=64), nullable=False),
        sa.Column("purpose", sa.String(length=16), nullable=False),
        sa.Column("attempts", sa.Integer(), nullable=False),
        sa.Column("sent_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("email", name="pk_email_codes"),
    )


def downgrade() -> None:
    op.drop_table("email_codes")
