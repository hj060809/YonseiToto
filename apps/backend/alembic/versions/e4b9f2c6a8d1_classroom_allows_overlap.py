"""classrooms.allows_overlap: 다른 수업과 겹쳐도 수강신청이 되는 강의실. room 을 32자로 늘림

학교 규칙: 강의실 칸이 '동영상콘텐츠' 또는 '동영상(중복수강가능)' 인 수업 시간은
다른 수업과 겹쳐도 신청된다. '동영상(중복수강불가)', '실시간온라인', 실제 강의실은 겹치면 안 된다.

건물 위치를 모르는 곳은 원본 이름을 room 에 둔다 (예: 스포츠(휘트니스센터)/운동장(신촌)).
16자로는 모자라서 32자로 늘린다.

Revision ID: e4b9f2c6a8d1
Revises: c7d2a4e8f1b6
"""

import sqlalchemy as sa
from alembic import op

revision = "e4b9f2c6a8d1"
down_revision = "c7d2a4e8f1b6"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("classrooms") as batch:
        batch.add_column(
            sa.Column("allows_overlap", sa.Boolean(), nullable=False, server_default=sa.false())
        )
        batch.alter_column("room", existing_type=sa.String(16), type_=sa.String(32))
    op.execute(
        "UPDATE classrooms SET allows_overlap = 1"
        " WHERE building_id IS NULL AND room IN ('동영상콘텐츠', '동영상(중복수강가능)')"
    )


def downgrade() -> None:
    with op.batch_alter_table("classrooms") as batch:
        batch.drop_column("allows_overlap")
        batch.alter_column("room", existing_type=sa.String(32), type_=sa.String(16))
