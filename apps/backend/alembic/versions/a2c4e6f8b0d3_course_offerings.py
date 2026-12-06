"""개설 단위와 이수구분을 course_offerings 로 (교차 개설)

한 수업을 여러 개설 단위가 함께 열고, 단위마다 이수구분이 다를 수 있다
(예: ECO2101-04 를 경제학전공은 전필, UIC 언더우드학부-경제학도 전필, 융합사회과학부는 MR 로 연다).
courses.offering_unit_id, classification_id 를 자식 표 course_offerings 로 옮긴다.
지금 값은 대표 (sort 0) 로 옮긴다. 예측기가 과목 특징으로 쓰던 값이다.

Revision ID: a2c4e6f8b0d3
Revises: f1a3c5e7b9d2
"""

import sqlalchemy as sa
from alembic import op

revision = "a2c4e6f8b0d3"
down_revision = "f1a3c5e7b9d2"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "course_offerings",
        sa.Column("course_id", sa.Integer(), nullable=False),
        sa.Column("offering_unit_id", sa.Integer(), nullable=False),
        sa.Column("classification_id", sa.Integer(), nullable=False),
        sa.Column("sort", sa.Integer(), nullable=False),
        sa.PrimaryKeyConstraint("course_id", "offering_unit_id", name="pk_course_offerings"),
        sa.ForeignKeyConstraint(
            ["course_id"],
            ["courses.id"],
            name="fk_course_offerings_course_id_courses",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["offering_unit_id"],
            ["offering_units.id"],
            name="fk_course_offerings_offering_unit_id_offering_units",
        ),
        sa.ForeignKeyConstraint(
            ["classification_id"],
            ["classifications.id"],
            name="fk_course_offerings_classification_id_classifications",
        ),
    )
    op.create_index(
        "ix_course_offerings_offering_unit_id", "course_offerings", ["offering_unit_id"]
    )
    op.execute(
        "INSERT INTO course_offerings (course_id, offering_unit_id, classification_id, sort)"
        " SELECT id, offering_unit_id, classification_id, 0 FROM courses"
    )
    op.drop_index("ix_courses_offering_unit_id", table_name="courses")
    with op.batch_alter_table("courses") as batch:
        batch.drop_constraint("fk_courses_offering_unit_id_offering_units", type_="foreignkey")
        batch.drop_constraint(
            "fk_courses_classification_id_classifications", type_="foreignkey"
        )
        batch.drop_column("offering_unit_id")
        batch.drop_column("classification_id")


def downgrade() -> None:
    with op.batch_alter_table("courses") as batch:
        batch.add_column(sa.Column("classification_id", sa.Integer(), nullable=True))
        batch.add_column(sa.Column("offering_unit_id", sa.Integer(), nullable=True))
    op.execute(
        "UPDATE courses SET"
        " classification_id = (SELECT o.classification_id FROM course_offerings o"
        "  WHERE o.course_id = courses.id ORDER BY o.sort LIMIT 1),"
        " offering_unit_id = (SELECT o.offering_unit_id FROM course_offerings o"
        "  WHERE o.course_id = courses.id ORDER BY o.sort LIMIT 1)"
    )
    with op.batch_alter_table("courses") as batch:
        batch.alter_column("classification_id", existing_type=sa.Integer(), nullable=False)
        batch.alter_column("offering_unit_id", existing_type=sa.Integer(), nullable=False)
        batch.create_foreign_key(
            "fk_courses_classification_id_classifications",
            "classifications",
            ["classification_id"],
            ["id"],
        )
        batch.create_foreign_key(
            "fk_courses_offering_unit_id_offering_units",
            "offering_units",
            ["offering_unit_id"],
            ["id"],
        )
    op.create_index("ix_courses_offering_unit_id", "courses", ["offering_unit_id"])
    op.drop_table("course_offerings")
