"""courses: 학점 실수, 정원·상한·전공자 정원 NULL 허용

편람의 모든 분반 (실습 분반 포함) 을 넣으려고 바꾼다.
마일리지 결과가 없는 분반은 정원·상한·전공자 정원을 NULL 로 둔다.
학점은 0.5 학점 과목이 있어 실수로 바꾼다.

Revision ID: c9d1e3f5a7b2
Revises: b7e2d4f6a8c1
"""

import sqlalchemy as sa
from alembic import op

revision = "c9d1e3f5a7b2"
down_revision = "b7e2d4f6a8c1"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("courses") as batch:
        batch.alter_column(
            "credits", existing_type=sa.Integer(), type_=sa.Float(), existing_nullable=False
        )
        for name in ("capacity", "max_mileage", "major_quota"):
            batch.alter_column(name, existing_type=sa.Integer(), nullable=True)


def downgrade() -> None:
    with op.batch_alter_table("courses") as batch:
        for name in ("capacity", "max_mileage", "major_quota"):
            batch.alter_column(name, existing_type=sa.Integer(), nullable=False)
        batch.alter_column(
            "credits", existing_type=sa.Float(), type_=sa.Integer(), existing_nullable=False
        )
