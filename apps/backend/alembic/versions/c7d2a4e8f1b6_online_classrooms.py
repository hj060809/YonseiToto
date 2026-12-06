"""classrooms.building_id 를 비울 수 있게 (온라인 수업 강의실)

온라인 수업 (동영상콘텐츠, 동영상(중복수강불가), 실시간온라인 등) 도 course_times 가
강의실로 가리킬 수 있게, 건물 없는 강의실을 허용한다.

Revision ID: c7d2a4e8f1b6
Revises: b3f6e1a9c4d2
"""

import sqlalchemy as sa
from alembic import op

revision = "c7d2a4e8f1b6"
down_revision = "b3f6e1a9c4d2"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("classrooms") as batch:
        batch.alter_column("building_id", existing_type=sa.String(16), nullable=True)


def downgrade() -> None:
    op.execute(
        "UPDATE course_times SET classroom_id = NULL WHERE classroom_id IN"
        " (SELECT id FROM classrooms WHERE building_id IS NULL)"
    )
    op.execute("DELETE FROM classrooms WHERE building_id IS NULL")
    with op.batch_alter_table("classrooms") as batch:
        batch.alter_column("building_id", existing_type=sa.String(16), nullable=False)
