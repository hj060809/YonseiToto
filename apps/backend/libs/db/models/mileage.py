"""과거 마일리지 수강신청 기록. engine(bet/data/loader.py)이 이 표들을 읽어 모델을 학습한다.

문자열 식별자는 종류마다 표 하나에 번호를 붙여 두고, 다른 표는 번호만 쓴다.
한 번 붙인 번호는 바꾸지 않는다. 저장한 모델(engine/bet/pretrained)이 이 번호를 기억한다.
engine 코드에서는 이 번호표를 vocabulary 라 부르고, 종류 이름은 아래 왼쪽 열이다.

    종류(engine)        표
    course_code         course_codes          학정번호 (예: KOR1001)
    department          offering_departments  과목을 연 학과의 코드 (예: 0101)
    classification      classifications       이수구분 (예: 전필)
    college             offering_colleges     과목을 연 대학의 코드 (예: s1101)

offering_departments.department_id 가 학생이 고르는 학과(departments)와 이어 준다.
엔진 요청의 majorDepartments 에는 offering_departments.id 를 넣는다.

열 이름은 Postgres(Supabase)에서 따옴표 없이 쓸 수 있게 snake_case 다.
    engine 의 maxMileage 는 max_mileage, isInMajor 는 is_in_major 처럼.

내용은 git 에 넣은 로컬 SQLite 파일(apps/backend/data/yonpick.db)에 있다.
Supabase 로 옮길 때는 `python -m libs.db.push`.
"""

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Float,
    ForeignKey,
    ForeignKeyConstraint,
    Integer,
    String,
)
from sqlalchemy.orm import Mapped, mapped_column

from libs.db.base import Base


class CourseCode(Base):
    """학정번호."""

    __tablename__ = "course_codes"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=False)
    code: Mapped[str] = mapped_column(String(16), unique=True)


class Classification(Base):
    """이수구분."""

    __tablename__ = "classifications"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=False)
    name: Mapped[str] = mapped_column(String(16), unique=True)


class OfferingCollege(Base):
    """과목을 연 대학의 코드."""

    __tablename__ = "offering_colleges"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=False)
    code: Mapped[str] = mapped_column(String(16), unique=True)


class OfferingDepartment(Base):
    """과목을 연 학과의 코드. 학생 학과와 맞는 코드면 department_id 가 있다."""

    __tablename__ = "offering_departments"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=False)
    code: Mapped[str] = mapped_column(String(16), unique=True)
    department_id: Mapped[str | None] = mapped_column(
        ForeignKey("departments.id", ondelete="SET NULL"), index=True
    )


class Semester(Base):
    """학기 번호 = 연도 × 2 − 1 (1학기), 연도 × 2 (2학기). 예: 2024-1 → 4047."""

    __tablename__ = "semesters"
    __table_args__ = (CheckConstraint("term IN (1, 2)", name="term"),)

    semester: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=False)
    year: Mapped[int]
    term: Mapped[int]


class CourseInfo(Base):
    """분반의 고정 정보 (학기 구분 없음)."""

    __tablename__ = "course_info"

    course_code_id: Mapped[int] = mapped_column(ForeignKey("course_codes.id"), primary_key=True)
    division: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=False)
    title: Mapped[str] = mapped_column(String(200))
    credits: Mapped[int]
    classification_id: Mapped[int] = mapped_column(ForeignKey("classifications.id"))
    offering_college_id: Mapped[int] = mapped_column(ForeignKey("offering_colleges.id"))
    offering_department_id: Mapped[int] = mapped_column(
        ForeignKey("offering_departments.id"), index=True
    )


class CourseTargetGrade(Base):
    """과목 대상 학년. 한 분반에 여러 행."""

    __tablename__ = "course_target_grades"
    __table_args__ = (
        ForeignKeyConstraint(
            ["course_code_id", "division"], ["course_info.course_code_id", "course_info.division"]
        ),
    )

    course_code_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=False)
    division: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=False)
    grade: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=False)


class Course(Base):
    """학기별 분반 정보."""

    __tablename__ = "courses"
    __table_args__ = (
        ForeignKeyConstraint(
            ["course_code_id", "division"], ["course_info.course_code_id", "course_info.division"]
        ),
    )

    semester: Mapped[int] = mapped_column(ForeignKey("semesters.semester"), primary_key=True)
    course_code_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=False)
    division: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=False)
    capacity: Mapped[int]
    max_mileage: Mapped[int]
    major_quota_percent: Mapped[int]


class CourseGradeQuota(Base):
    """학기별 학년 정원. 0 이면 학년 정원 없음."""

    __tablename__ = "course_grade_quotas"
    __table_args__ = (
        ForeignKeyConstraint(
            ["semester", "course_code_id", "division"],
            ["courses.semester", "courses.course_code_id", "courses.division"],
        ),
    )

    semester: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=False)
    course_code_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=False)
    division: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=False)
    grade: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=False)
    quota: Mapped[int]


class Bid(Base):
    """신청 기록 하나."""

    __tablename__ = "bids"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=False)
    semester: Mapped[int] = mapped_column(ForeignKey("semesters.semester"), index=True)
    course_code_id: Mapped[int] = mapped_column(ForeignKey("course_codes.id"))
    division: Mapped[int]
    grade: Mapped[int]
    is_in_major: Mapped[bool] = mapped_column(Boolean)
    mileage: Mapped[int]
    requested: Mapped[int]
    is_graduate: Mapped[bool] = mapped_column(Boolean)
    is_first: Mapped[bool] = mapped_column(Boolean)
    is_registered: Mapped[bool] = mapped_column(Boolean)
    credit_completion_rate: Mapped[float] = mapped_column(Float)
    earned_bef_per_allowed: Mapped[float] = mapped_column(Float)
