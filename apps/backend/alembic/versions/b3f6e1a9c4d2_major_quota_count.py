"""classes.major_quota_percent → major_quota

값은 처음부터 비율이 아니라 전공자 정원 인원수였다 (공식 수업시간표의 '25(Y)' 의 25).
이름만 바꾸고 값은 그대로 둔다.

Revision ID: b3f6e1a9c4d2
Revises: 8a41d2c7e9b3
"""

from alembic import op

revision = "b3f6e1a9c4d2"
down_revision = "8a41d2c7e9b3"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("ALTER TABLE classes RENAME COLUMN major_quota_percent TO major_quota")


def downgrade() -> None:
    op.execute("ALTER TABLE classes RENAME COLUMN major_quota TO major_quota_percent")
