"""courses: 폐강 칸 (closed)

편람의 폐강 분반도 DB 에 넣는다. 폐강 분반은 시간표 후보와 과목 목록에서 뺀다.

Revision ID: d2f4a6b8c0e1
Revises: c9d1e3f5a7b2
"""

import sqlalchemy as sa
from alembic import op

revision = "d2f4a6b8c0e1"
down_revision = "c9d1e3f5a7b2"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("courses") as batch:
        batch.add_column(
            sa.Column("closed", sa.Boolean(), server_default=sa.false(), nullable=False)
        )


def downgrade() -> None:
    with op.batch_alter_table("courses") as batch:
        batch.drop_column("closed")
