"""과목을 학기별로: classes 를 courses 로 합치고 학정 번호는 course_codes 로

과목명, 학점, 대상 학년이 학기·개설 단위마다 달라서 (과목명 변경, 교차 개설)
학기와 상관없는 courses (학정 번호 하나에 한 줄) 와 학기별 분반 classes 를 나누지 않고
학기별 과목 courses ((학기, 학정 번호, 분반, 실습 분반) 하나에 한 줄) 하나로 합친다.

    옛 courses            → course_codes (id, code). 번호를 그대로 옮긴다
                            (engine 의 course_code, semester_courses, 시간표 JSON 이 이 번호를 쓴다)
    옛 classes + courses  → courses. id 는 옛 classes.id 그대로 (bids 등이 가리키던 번호)
                            title, credits, area_id 는 그 학정 번호의 옛 값으로 채운다
    course_target_grades  → 학기별 과목마다 옛 학정 번호의 대상 학년을 복사
    classes.professor_id  → course_professor. '김대원,홍승희' 처럼 쉼표로 합친 교수 이름은 나눈다
    course_grade_quotas, course_times, bids 의 class_id → course_id
    semester_courses.course_code_id 는 course_codes 를 가리킨다

SQLite 와 Postgres 에서 같게 돌도록, 내용을 임시 표에 옮겨 두고 옛 표를 지운 뒤
새 표를 만들어 다시 넣는다 (제약·인덱스 이름이 겹치지 않게).

되돌리기는 지원하지 않는다 (학기별 과목명을 하나로 합칠 수 없다). 백업 DB 를 쓴다.

Revision ID: f1a3c5e7b9d2
Revises: e4b9f2c6a8d1
"""

import sqlalchemy as sa
from alembic import op

revision = "f1a3c5e7b9d2"
down_revision = "e4b9f2c6a8d1"
branch_labels = None
depends_on = None

# 임시 표 이름 → 옮길 내용
STASH = {
    "tmp_course_codes": "SELECT id, code FROM courses",
    "tmp_courses": (
        "SELECT cl.id, cl.course_id AS course_code_id, c.title, cl.semester, cl.division,"
        " cl.practice_division, c.area_id, c.credits, cl.classification_id,"
        " cl.offering_unit_id, cl.capacity, cl.max_mileage, cl.major_quota,"
        " cl.professor_id"
        " FROM classes cl JOIN courses c ON c.id = cl.course_id"
    ),
    "tmp_target_grades": (
        "SELECT cl.id AS course_id, g.grade"
        " FROM classes cl JOIN course_target_grades g ON g.course_id = cl.course_id"
    ),
    "tmp_grade_quotas": "SELECT class_id AS course_id, grade, quota FROM course_grade_quotas",
    "tmp_times": "SELECT class_id AS course_id, day, period, classroom_id FROM course_times",
    "tmp_bids": (
        "SELECT id, class_id AS course_id, grade, is_in_major, mileage, requested, is_graduate,"
        " is_first, is_registered, credit_completion_rate, earned_bef_per_allowed FROM bids"
    ),
    "tmp_semester_courses": (
        "SELECT user_id, semester, course_code_id, title, level, is_retake, sort"
        " FROM semester_courses"
    ),
}


def _create_tables() -> None:
    op.create_table(
        "course_codes",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("code", sa.String(16), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_course_codes"),
        sa.UniqueConstraint("code", name="uq_course_codes_code"),
    )
    op.create_table(
        "courses",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("course_code_id", sa.Integer(), nullable=False),
        sa.Column("title", sa.String(200), nullable=False),
        sa.Column("semester", sa.Integer(), nullable=False),
        sa.Column("division", sa.Integer(), nullable=False),
        sa.Column("practice_division", sa.Integer(), server_default="0", nullable=False),
        sa.Column("area_id", sa.Integer(), nullable=True),
        sa.Column("credits", sa.Integer(), nullable=False),
        sa.Column("classification_id", sa.Integer(), nullable=False),
        sa.Column("offering_unit_id", sa.Integer(), nullable=False),
        sa.Column("capacity", sa.Integer(), nullable=False),
        sa.Column("max_mileage", sa.Integer(), nullable=False),
        sa.Column("major_quota", sa.Integer(), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_courses"),
        sa.ForeignKeyConstraint(
            ["course_code_id"], ["course_codes.id"], name="fk_courses_course_code_id_course_codes"
        ),
        sa.ForeignKeyConstraint(
            ["semester"], ["semesters.semester"], name="fk_courses_semester_semesters"
        ),
        sa.ForeignKeyConstraint(["area_id"], ["areas.id"], name="fk_courses_area_id_areas"),
        sa.ForeignKeyConstraint(
            ["classification_id"],
            ["classifications.id"],
            name="fk_courses_classification_id_classifications",
        ),
        sa.ForeignKeyConstraint(
            ["offering_unit_id"],
            ["offering_units.id"],
            name="fk_courses_offering_unit_id_offering_units",
        ),
        sa.UniqueConstraint(
            "semester",
            "course_code_id",
            "division",
            "practice_division",
            name="uq_courses_semester",
        ),
    )
    op.create_index("ix_courses_course_code_id", "courses", ["course_code_id"])
    op.create_index("ix_courses_semester", "courses", ["semester"])
    op.create_index("ix_courses_offering_unit_id", "courses", ["offering_unit_id"])

    def child(name: str, *columns: sa.Column, pk: list[str]) -> None:
        op.create_table(
            name,
            sa.Column("course_id", sa.Integer(), nullable=False),
            *columns,
            sa.PrimaryKeyConstraint(*pk, name=f"pk_{name}"),
            sa.ForeignKeyConstraint(
                ["course_id"],
                ["courses.id"],
                name=f"fk_{name}_course_id_courses",
                ondelete="CASCADE",
            ),
        )

    child(
        "course_target_grades",
        sa.Column("grade", sa.Integer(), nullable=False),
        pk=["course_id", "grade"],
    )
    child(
        "course_professor",
        sa.Column("professor_id", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(
            ["professor_id"], ["professors.id"], name="fk_course_professor_professor_id_professors"
        ),
        pk=["course_id", "professor_id"],
    )
    child(
        "course_grade_quotas",
        sa.Column("grade", sa.Integer(), nullable=False),
        sa.Column("quota", sa.Integer(), nullable=False),
        pk=["course_id", "grade"],
    )
    child(
        "course_times",
        sa.Column("day", sa.Integer(), nullable=False),
        sa.Column("period", sa.Integer(), nullable=False),
        sa.Column("classroom_id", sa.Integer(), nullable=True),
        sa.ForeignKeyConstraint(
            ["classroom_id"], ["classrooms.id"], name="fk_course_times_classroom_id_classrooms"
        ),
        pk=["course_id", "day", "period"],
    )
    op.create_table(
        "bids",
        sa.Column("id", sa.Integer(), autoincrement=False, nullable=False),
        sa.Column("course_id", sa.Integer(), nullable=False),
        sa.Column("grade", sa.Integer(), nullable=False),
        sa.Column("is_in_major", sa.Boolean(), nullable=False),
        sa.Column("mileage", sa.Integer(), nullable=False),
        sa.Column("requested", sa.Integer(), nullable=False),
        sa.Column("is_graduate", sa.Boolean(), nullable=False),
        sa.Column("is_first", sa.Boolean(), nullable=False),
        sa.Column("is_registered", sa.Boolean(), nullable=False),
        sa.Column("credit_completion_rate", sa.Float(), nullable=False),
        sa.Column("earned_bef_per_allowed", sa.Float(), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_bids"),
        sa.ForeignKeyConstraint(["course_id"], ["courses.id"], name="fk_bids_course_id_courses"),
    )
    op.create_index("ix_bids_course_id", "bids", ["course_id"])
    op.create_table(
        "semester_courses",
        sa.Column("user_id", sa.String(36), nullable=False),
        sa.Column("semester", sa.Integer(), autoincrement=False, nullable=False),
        sa.Column("course_code_id", sa.Integer(), nullable=False),
        sa.Column("title", sa.String(200), nullable=False),
        sa.Column("level", sa.String(8), nullable=False),
        sa.Column("is_retake", sa.Boolean(), nullable=False),
        sa.Column("sort", sa.Integer(), nullable=False),
        sa.PrimaryKeyConstraint(
            "user_id", "semester", "course_code_id", name="pk_semester_courses"
        ),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name="fk_semester_courses_user_id_users", ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["course_code_id"],
            ["course_codes.id"],
            name="fk_semester_courses_course_code_id_course_codes",
        ),
        sa.CheckConstraint(
            "level IN ('required', 'wanted', 'optional', 'excluded')",
            name="ck_semester_courses_level",
        ),
    )


def _split_professors(conn) -> None:
    """tmp_courses.professor_id → course_professor. 쉼표로 합친 이름은 교수 한 명씩으로 나눈다."""
    names = dict(conn.execute(sa.text("SELECT id, name FROM professors")).all())
    by_name = {n: i for i, n in names.items() if "," not in n}
    next_id = max(names, default=0) + 1
    rows = set()
    for course_id, professor_id in conn.execute(
        sa.text("SELECT id, professor_id FROM tmp_courses WHERE professor_id IS NOT NULL")
    ):
        for name in (n.strip() for n in names[professor_id].split(",")):
            if not name:
                continue
            if name not in by_name:
                conn.execute(
                    sa.text("INSERT INTO professors (id, name) VALUES (:i, :n)"),
                    {"i": next_id, "n": name},
                )
                by_name[name] = next_id
                next_id += 1
            rows.add((course_id, by_name[name]))
    if rows:
        conn.execute(
            sa.text("INSERT INTO course_professor (course_id, professor_id) VALUES (:c, :p)"),
            [{"c": c, "p": p} for c, p in sorted(rows)],
        )
    # 합친 이름 줄은 이제 아무도 가리키지 않는다
    conn.execute(sa.text("DELETE FROM professors WHERE name LIKE '%,%'"))


def upgrade() -> None:
    conn = op.get_bind()
    for name, query in STASH.items():
        op.execute(f"CREATE TABLE {name} AS {query}")
    for name in (
        "bids",
        "course_times",
        "course_grade_quotas",
        "course_target_grades",
        "semester_courses",
        "classes",
        "courses",
    ):
        op.drop_table(name)
    _create_tables()
    op.execute("INSERT INTO course_codes (id, code) SELECT id, code FROM tmp_course_codes")
    op.execute(
        "INSERT INTO courses (id, course_code_id, title, semester, division, practice_division,"
        " area_id, credits, classification_id, offering_unit_id, capacity, max_mileage,"
        " major_quota)"
        " SELECT id, course_code_id, title, semester, division, practice_division, area_id,"
        " credits, classification_id, offering_unit_id, capacity, max_mileage, major_quota"
        " FROM tmp_courses"
    )
    op.execute(
        "INSERT INTO course_target_grades (course_id, grade) SELECT course_id, grade"
        " FROM tmp_target_grades"
    )
    op.execute(
        "INSERT INTO course_grade_quotas (course_id, grade, quota)"
        " SELECT course_id, grade, quota FROM tmp_grade_quotas"
    )
    op.execute(
        "INSERT INTO course_times (course_id, day, period, classroom_id)"
        " SELECT course_id, day, period, classroom_id FROM tmp_times"
    )
    op.execute(
        "INSERT INTO bids (id, course_id, grade, is_in_major, mileage, requested, is_graduate,"
        " is_first, is_registered, credit_completion_rate, earned_bef_per_allowed)"
        " SELECT id, course_id, grade, is_in_major, mileage, requested, is_graduate, is_first,"
        " is_registered, credit_completion_rate, earned_bef_per_allowed FROM tmp_bids"
    )
    op.execute(
        "INSERT INTO semester_courses (user_id, semester, course_code_id, title, level,"
        " is_retake, sort)"
        " SELECT user_id, semester, course_code_id, title, level, is_retake, sort"
        " FROM tmp_semester_courses"
    )
    _split_professors(conn)
    for name in STASH:
        op.drop_table(name)


def downgrade() -> None:
    raise NotImplementedError(
        "학기별 과목을 학정 번호 하나로 합칠 수 없어 되돌리지 않는다. 백업 DB 를 쓴다."
    )
