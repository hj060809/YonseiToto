"""profile is_graduate

학년과 졸업·수료 신청을 내 정보(프로필)에만 둔다.
- profiles.is_graduate 를 더하고, 이미 적은 학생은 가장 최근 학기 정보의 값을 옮겨 둔다.
- semester_statuses 의 grade, is_graduate 는 프로필과 겹치므로 지운다 (학년은 이미 프로필에 있다).

Revision ID: e3a5c7d9f1b4
Revises: d2f4a6b8c0e1
"""

import sqlalchemy as sa
from alembic import op

revision = "e3a5c7d9f1b4"
down_revision = "d2f4a6b8c0e1"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("profiles", schema=None) as batch_op:
        batch_op.add_column(sa.Column("is_graduate", sa.Boolean(), nullable=True))
    op.execute(
        """
        UPDATE profiles SET is_graduate = (
            SELECT s.is_graduate FROM semester_statuses s
            WHERE s.user_id = profiles.user_id
            ORDER BY s.semester DESC
            LIMIT 1
        )
        """
    )
    with op.batch_alter_table("semester_statuses", schema=None) as batch_op:
        batch_op.drop_constraint(op.f("ck_semester_statuses_grade"), type_="check")
        batch_op.drop_column("grade")
        batch_op.drop_column("is_graduate")


def downgrade() -> None:
    # 지운 칸을 되살리고 프로필 값으로 채운다
    with op.batch_alter_table("semester_statuses", schema=None) as batch_op:
        batch_op.add_column(sa.Column("grade", sa.Integer(), nullable=True))
        batch_op.add_column(sa.Column("is_graduate", sa.Boolean(), nullable=True))
    op.execute(
        """
        UPDATE semester_statuses SET
            grade = (SELECT p.grade FROM profiles p WHERE p.user_id = semester_statuses.user_id),
            is_graduate = (
                SELECT p.is_graduate FROM profiles p WHERE p.user_id = semester_statuses.user_id
            )
        """
    )
    op.execute("UPDATE semester_statuses SET grade = 1 WHERE grade IS NULL")
    with op.batch_alter_table("semester_statuses", schema=None) as batch_op:
        batch_op.alter_column("grade", existing_type=sa.Integer(), nullable=False)
        batch_op.create_check_constraint(
            op.f("ck_semester_statuses_grade"), "grade BETWEEN 1 AND 5"
        )
    with op.batch_alter_table("profiles", schema=None) as batch_op:
        batch_op.drop_column("is_graduate")
