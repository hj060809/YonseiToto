"""courses, classes and campus tables

DB.md 의 스키마로 바꾼다.

과목·마일리지
    course_codes + course_info  → courses (과목) + classes (학기별 분반)
    courses (예전 학기별 분반)   → classes
    offering_departments        → offering_units (offering_colleges 는 버린다)
    course_target_grades        분반 단위 → 과목 단위
    course_grade_quotas, bids   (학기, 학정 번호, 분반) → class_id
    새 표: areas, professors, course_times
    번호는 그대로 둔다: courses.id = 예전 course_codes.id, offering_units.id = 예전 offering_departments.id.
    그래서 semester_courses.course_code_id 와 시간표 sections 의 course_code_id 는 바꾸지 않아도 된다.
    과목 정보(course_info)가 없는 MAT3122 의 신청 기록 179건은 옮기지 않는다.

소속 정보
    departments.note, 규칙 표의 admission_year_to, grade_to, reason, source, priority 를 지운다.
    규칙 행은 모두 지운다. `python -m libs.catalog.load` 로 crawl/ 의 CSV 에서 다시 채운다.
    새 표: buildings, classrooms, anchors

Postgres 에서는 제약·색인 이름이 겹치면 안 되므로, 옮길 내용을 이름 없는 임시 표(CREATE TABLE AS)에
담아 두고 옛 표를 지운 뒤 새 표를 만들어 채운다.

되돌리기는 지원하지 않는다 (예전 표 구조로 나누어 옮기는 일이 커서). 되돌리려면 DB 파일 백업을 쓴다.

Revision ID: 8a41d2c7e9b3
Revises: 5e1c9a7b3d20
"""

from alembic import op
import sqlalchemy as sa

revision = "8a41d2c7e9b3"
down_revision = "5e1c9a7b3d20"
branch_labels = None
depends_on = None


def _run(sql: str) -> None:
    op.execute(sa.text(sql))


def upgrade() -> None:
    # 1. 옮길 내용을 임시 표에 담는다 -------------------------------------------------
    _run(
        """
        CREATE TABLE tmp_units AS
        SELECT o.id, o.code AS name, o.department_id, d.college_id
        FROM offering_departments o LEFT JOIN departments d ON d.id = o.department_id
        """
    )
    # 과목: 분반 중 가장 작은 분반의 과목명과 학점
    _run(
        """
        CREATE TABLE tmp_courses AS
        SELECT c.id, c.code, i.title, i.credits
        FROM course_codes c
        JOIN course_info i ON i.course_code_id = c.id
        WHERE i.division = (SELECT MIN(x.division) FROM course_info x WHERE x.course_code_id = c.id)
        """
    )
    _run(
        """
        CREATE TABLE tmp_targets AS
        SELECT DISTINCT course_code_id AS course_id, grade FROM course_target_grades
        """
    )
    _run(
        """
        CREATE TABLE tmp_classes AS
        SELECT ROW_NUMBER() OVER (ORDER BY c.semester, c.course_code_id, c.division) AS id,
               c.semester, c.course_code_id AS course_id, c.division,
               i.classification_id, i.offering_department_id AS offering_unit_id,
               c.capacity, c.max_mileage, c.major_quota_percent
        FROM courses c
        JOIN course_info i ON i.course_code_id = c.course_code_id AND i.division = c.division
        """
    )
    _run(
        """
        CREATE TABLE tmp_quotas AS
        SELECT t.id AS class_id, q.grade, q.quota
        FROM course_grade_quotas q
        JOIN tmp_classes t ON t.semester = q.semester AND t.course_id = q.course_code_id
                          AND t.division = q.division
        """
    )
    _run(
        """
        CREATE TABLE tmp_bids AS
        SELECT b.id, t.id AS class_id, b.grade, b.is_in_major, b.mileage, b.requested,
               b.is_graduate, b.is_first, b.is_registered, b.credit_completion_rate,
               b.earned_bef_per_allowed
        FROM bids b
        JOIN tmp_classes t ON t.semester = b.semester AND t.course_id = b.course_code_id
                          AND t.division = b.division
        """
    )

    # 2. 옛 표를 지운다 -------------------------------------------------------------
    with op.batch_alter_table("semester_courses") as batch:
        batch.drop_constraint("fk_semester_courses_course_code_id_course_codes", type_="foreignkey")
    for table in (
        "bids",
        "course_grade_quotas",
        "course_target_grades",
        "courses",
        "course_info",
        "course_codes",
        "offering_departments",
        "offering_colleges",
    ):
        op.drop_table(table)

    # 3. 새 표 -----------------------------------------------------------------------
    op.create_table(
        "buildings",
        sa.Column("id", sa.String(16), nullable=False),
        sa.Column("name", sa.String(64), nullable=False),
        sa.Column("campus", sa.String(8), nullable=False),
        sa.Column("latitude", sa.Float(), nullable=False),
        sa.Column("longitude", sa.Float(), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_buildings")),
    )
    op.create_table(
        "classrooms",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("building_id", sa.String(16), nullable=False),
        sa.Column("room", sa.String(16), nullable=False),
        sa.Column("name", sa.String(80), nullable=False),
        sa.ForeignKeyConstraint(
            ["building_id"], ["buildings.id"], name=op.f("fk_classrooms_building_id_buildings")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_classrooms")),
        sa.UniqueConstraint("building_id", "room", name=op.f("uq_classrooms_building_id")),
    )
    op.create_index(op.f("ix_classrooms_building_id"), "classrooms", ["building_id"])
    op.create_table(
        "anchors",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("campus", sa.String(8), nullable=False),
        sa.Column("name", sa.String(32), nullable=False),
        sa.Column("latitude", sa.Float(), nullable=False),
        sa.Column("longitude", sa.Float(), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_anchors")),
    )
    op.create_table(
        "areas",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(32), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_areas")),
        sa.UniqueConstraint("name", name=op.f("uq_areas_name")),
    )
    op.create_table(
        "professors",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(64), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_professors")),
    )
    op.create_table(
        "offering_units",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("college_id", sa.String(32), nullable=True),
        sa.Column("department_id", sa.String(32), nullable=True),
        sa.Column("name", sa.String(64), nullable=False),
        sa.ForeignKeyConstraint(
            ["college_id"], ["colleges.id"],
            name=op.f("fk_offering_units_college_id_colleges"), ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["department_id"], ["departments.id"],
            name=op.f("fk_offering_units_department_id_departments"), ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_offering_units")),
        sa.UniqueConstraint("name", name=op.f("uq_offering_units_name")),
    )
    op.create_index(op.f("ix_offering_units_college_id"), "offering_units", ["college_id"])
    op.create_index(op.f("ix_offering_units_department_id"), "offering_units", ["department_id"])
    op.create_table(
        "courses",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("code", sa.String(16), nullable=False),
        sa.Column("area_id", sa.Integer(), nullable=True),
        sa.Column("title", sa.String(200), nullable=False),
        sa.Column("credits", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(["area_id"], ["areas.id"], name=op.f("fk_courses_area_id_areas")),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_courses")),
        sa.UniqueConstraint("code", name=op.f("uq_courses_code")),
    )
    op.create_table(
        "course_target_grades",
        sa.Column("course_id", sa.Integer(), nullable=False),
        sa.Column("grade", sa.Integer(), autoincrement=False, nullable=False),
        sa.ForeignKeyConstraint(
            ["course_id"], ["courses.id"], name=op.f("fk_course_target_grades_course_id_courses")
        ),
        sa.PrimaryKeyConstraint("course_id", "grade", name=op.f("pk_course_target_grades")),
    )
    op.create_table(
        "classes",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("semester", sa.Integer(), nullable=False),
        sa.Column("course_id", sa.Integer(), nullable=False),
        sa.Column("division", sa.Integer(), nullable=False),
        sa.Column("practice_division", sa.Integer(), server_default="0", nullable=False),
        sa.Column("professor_id", sa.Integer(), nullable=True),
        sa.Column("classification_id", sa.Integer(), nullable=False),
        sa.Column("offering_unit_id", sa.Integer(), nullable=False),
        sa.Column("capacity", sa.Integer(), nullable=False),
        sa.Column("max_mileage", sa.Integer(), nullable=False),
        sa.Column("major_quota_percent", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(
            ["semester"], ["semesters.semester"], name=op.f("fk_classes_semester_semesters")
        ),
        sa.ForeignKeyConstraint(["course_id"], ["courses.id"], name=op.f("fk_classes_course_id_courses")),
        sa.ForeignKeyConstraint(
            ["professor_id"], ["professors.id"], name=op.f("fk_classes_professor_id_professors")
        ),
        sa.ForeignKeyConstraint(
            ["classification_id"], ["classifications.id"],
            name=op.f("fk_classes_classification_id_classifications"),
        ),
        sa.ForeignKeyConstraint(
            ["offering_unit_id"], ["offering_units.id"],
            name=op.f("fk_classes_offering_unit_id_offering_units"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_classes")),
        sa.UniqueConstraint(
            "semester", "course_id", "division", "practice_division", name=op.f("uq_classes_semester")
        ),
    )
    op.create_index(op.f("ix_classes_semester"), "classes", ["semester"])
    op.create_index(op.f("ix_classes_course_id"), "classes", ["course_id"])
    op.create_index(op.f("ix_classes_offering_unit_id"), "classes", ["offering_unit_id"])
    op.create_table(
        "course_grade_quotas",
        sa.Column("class_id", sa.Integer(), nullable=False),
        sa.Column("grade", sa.Integer(), autoincrement=False, nullable=False),
        sa.Column("quota", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(
            ["class_id"], ["classes.id"],
            name=op.f("fk_course_grade_quotas_class_id_classes"), ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("class_id", "grade", name=op.f("pk_course_grade_quotas")),
    )
    op.create_table(
        "course_times",
        sa.Column("class_id", sa.Integer(), nullable=False),
        sa.Column("day", sa.Integer(), autoincrement=False, nullable=False),
        sa.Column("period", sa.Integer(), autoincrement=False, nullable=False),
        sa.Column("classroom_id", sa.Integer(), nullable=True),
        sa.ForeignKeyConstraint(
            ["class_id"], ["classes.id"],
            name=op.f("fk_course_times_class_id_classes"), ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["classroom_id"], ["classrooms.id"], name=op.f("fk_course_times_classroom_id_classrooms")
        ),
        sa.PrimaryKeyConstraint("class_id", "day", "period", name=op.f("pk_course_times")),
    )
    op.create_table(
        "bids",
        sa.Column("id", sa.Integer(), autoincrement=False, nullable=False),
        sa.Column("class_id", sa.Integer(), nullable=False),
        sa.Column("grade", sa.Integer(), nullable=False),
        sa.Column("is_in_major", sa.Boolean(), nullable=False),
        sa.Column("mileage", sa.Integer(), nullable=False),
        sa.Column("requested", sa.Integer(), nullable=False),
        sa.Column("is_graduate", sa.Boolean(), nullable=False),
        sa.Column("is_first", sa.Boolean(), nullable=False),
        sa.Column("is_registered", sa.Boolean(), nullable=False),
        sa.Column("credit_completion_rate", sa.Float(), nullable=False),
        sa.Column("earned_bef_per_allowed", sa.Float(), nullable=False),
        sa.ForeignKeyConstraint(["class_id"], ["classes.id"], name=op.f("fk_bids_class_id_classes")),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_bids")),
    )
    op.create_index(op.f("ix_bids_class_id"), "bids", ["class_id"])

    # 4. 임시 표에서 채운다 ---------------------------------------------------------
    _run("INSERT INTO offering_units (id, college_id, department_id, name) "
         "SELECT id, college_id, department_id, name FROM tmp_units")
    _run("INSERT INTO courses (id, code, title, credits) SELECT id, code, title, credits FROM tmp_courses")
    _run("INSERT INTO course_target_grades (course_id, grade) SELECT course_id, grade FROM tmp_targets")
    _run(
        "INSERT INTO classes (id, semester, course_id, division, practice_division, classification_id,"
        " offering_unit_id, capacity, max_mileage, major_quota_percent)"
        " SELECT id, semester, course_id, division, 0, classification_id, offering_unit_id, capacity,"
        " max_mileage, major_quota_percent FROM tmp_classes"
    )
    _run("INSERT INTO course_grade_quotas (class_id, grade, quota) SELECT class_id, grade, quota FROM tmp_quotas")
    _run(
        "INSERT INTO bids (id, class_id, grade, is_in_major, mileage, requested, is_graduate, is_first,"
        " is_registered, credit_completion_rate, earned_bef_per_allowed)"
        " SELECT id, class_id, grade, is_in_major, mileage, requested, is_graduate, is_first,"
        " is_registered, credit_completion_rate, earned_bef_per_allowed FROM tmp_bids"
    )
    for table in ("tmp_units", "tmp_courses", "tmp_targets", "tmp_classes", "tmp_quotas", "tmp_bids"):
        op.drop_table(table)

    with op.batch_alter_table("semester_courses") as batch:
        batch.create_foreign_key(
            op.f("fk_semester_courses_course_code_id_courses"), "courses", ["course_code_id"], ["id"]
        )

    # 5. 소속 정보 -------------------------------------------------------------------
    _run("DELETE FROM budget_rules")
    _run("DELETE FROM graduation_rules")
    with op.batch_alter_table("budget_rules") as batch:
        for column in ("admission_year_to", "grade_to", "reason", "source", "priority"):
            batch.drop_column(column)
    with op.batch_alter_table("graduation_rules") as batch:
        for column in ("admission_year_to", "reason", "source", "priority"):
            batch.drop_column(column)
        batch.alter_column("credits", existing_type=sa.Integer(), nullable=False)
    # departments 는 다른 표가 가리키므로 SQLite 에서 표를 새로 만드는 batch 를 쓰면 외래 키 검사에 걸린다.
    # ALTER TABLE ... DROP COLUMN 은 SQLite 3.35 이상과 Postgres 모두 된다
    _run("ALTER TABLE departments DROP COLUMN note")


def downgrade() -> None:
    raise NotImplementedError("이 마이그레이션은 되돌릴 수 없어요. DB 백업을 쓰세요.")
