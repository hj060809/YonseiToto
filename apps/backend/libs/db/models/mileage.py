"""과목과 마일리지 기록. engine(bet/data/loader.py)이 이 표들을 읽어 모델을 학습한다.

    course_codes   학정 번호 (학기와 상관없는 과목 번호)
    courses        학기별 과목. (학기, 학정 번호, 분반, 실습 분반) 하나에 한 줄
    bids           신청 기록 한 건. 학기별 과목(courses)을 가리킨다

번호는 한 번 붙이면 바꾸지 않는다. 저장한 모델(engine/bet/pretrained)이 이 번호를 기억한다.
engine 에 넘기는 값과 표의 대응
    course_code     course_codes.id (= courses.course_code_id)
    division        courses.division
    classification  course_offerings.classification_id (sort 0, 대표)
    departure       course_offerings.offering_unit_id (sort 0, 대표)
    college         개설 단위의 단과대학 (colleges.sort + 1, 단과대학이 없으면 0)

offering_units.department_id 가 학생이 고르는 학과(departments)와 이어 준다.
엔진 요청의 majorDepartments 에는 offering_units.id 를 넣는다.
열 이름은 Postgres(Supabase)에서 따옴표 없이 쓸 수 있게 snake_case 다.

내용은 git 에 넣은 로컬 SQLite 파일(crawl/data/yonpick.db)에 있다.
Supabase 로 옮길 때는 `python -m libs.db.push`.
"""

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Float,
    ForeignKey,
    Integer,
    String,
    UniqueConstraint,
    false,
)
from sqlalchemy.orm import Mapped, mapped_column

from libs.db.base import Base


class Semester(Base):
    """학기 번호 = 연도 × 2 − 1 (1학기), 연도 × 2 (2학기). 예: 2024-1 → 4047."""

    __tablename__ = "semesters"
    __table_args__ = (CheckConstraint("term IN (1, 2)", name="term"),)

    semester: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=False)
    year: Mapped[int]
    term: Mapped[int]


class Classification(Base):
    """이수구분 (예: 전필, 대교)."""

    __tablename__ = "classifications"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=False)
    name: Mapped[str] = mapped_column(String(16), unique=True)


class Area(Base):
    """대학교양 세부 영역 (예: 문학과예술)."""

    __tablename__ = "areas"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(32), unique=True)


class OfferingUnit(Base):
    """과목을 여는 단위 (학과, 학부, 센터 등). 학생 학과와 이어지면 department_id 가 있다.

    name 은 수업시간표의 개설 학과 이름. 예전 마일리지 데이터에서 온 단위는 학과 코드(예: 0101)다.
    """

    __tablename__ = "offering_units"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    college_id: Mapped[str | None] = mapped_column(
        ForeignKey("colleges.id", ondelete="SET NULL"), index=True
    )
    department_id: Mapped[str | None] = mapped_column(
        ForeignKey("departments.id", ondelete="SET NULL"), index=True
    )
    name: Mapped[str] = mapped_column(String(64), unique=True)


class CourseCode(Base):
    """학정 번호 (예: KOR1001). 학기와 상관없는 과목 번호.

    id 는 engine 의 course_code 번호이고, 학생이 고른 과목 (semester_courses) 과
    시간표 (semester_timetables.sections 의 course_code_id) 도 이 번호를 쓴다.
    """

    __tablename__ = "course_codes"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    code: Mapped[str] = mapped_column(String(16), unique=True)


class Professor(Base):
    """교수."""

    __tablename__ = "professors"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(64))


class Course(Base):
    """학기별 과목. (학기, 학정 번호, 분반, 실습 분반) 하나에 한 줄.

    실습 분반은 편람의 학정번호-분반-실습분반 의 마지막 번호다 (예: EEE4610-01-02 이면 2).
    실습 분반마다 수업 시간과 마일리지 결과가 따로 있다. 실습 분반이 없는 과목은 0.

    과목명, 학점, 대상 학년은 학기·분반마다 다를 수 있어서 (과목명 변경) 이 줄에 둔다.
    개설 단위와 이수구분은 한 수업을 여러 단위가 함께 열 수 있어서 (교차 개설)
    course_offerings 에 둔다.
    """

    __tablename__ = "courses"
    __table_args__ = (
        UniqueConstraint("semester", "course_code_id", "division", "practice_division"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    course_code_id: Mapped[int] = mapped_column(ForeignKey("course_codes.id"), index=True)
    title: Mapped[str] = mapped_column(String(200))
    semester: Mapped[int] = mapped_column(ForeignKey("semesters.semester"), index=True)
    division: Mapped[int]
    practice_division: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    area_id: Mapped[int | None] = mapped_column(ForeignKey("areas.id"))
    credits: Mapped[float] = mapped_column(Float)  # 0.5 학점 과목이 있다 (채플, RC자기주도활동)
    # 폐강 (편람의 폐강 표시). 폐강 분반도 기록으로 두되 시간표 후보와 과목 목록에서는 뺀다
    closed: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false())
    # 아래 셋은 마일리지 결과에서만 알 수 있다. 결과를 받지 않았거나 빈 응답이면 NULL
    capacity: Mapped[int | None]
    max_mileage: Mapped[int | None]
    major_quota: Mapped[int | None]  # 전공자 정원 (명)


class CourseOffering(Base):
    """과목의 개설 목록. 교차 개설이면 여러 행.

    예: ECO2101 을 경제학전공은 전필, UIC 는 MR 로 연다.

    sort 0 이 대표다. 예측기는 과목 특징 (개설 학과, 이수구분, 단과대학) 으로 대표 값을 쓴다.
    전공자 판정은 모든 행을 본다 (학생 학과가 연 행이 하나라도 있으면 전공자).
    """

    __tablename__ = "course_offerings"

    course_id: Mapped[int] = mapped_column(
        ForeignKey("courses.id", ondelete="CASCADE"), primary_key=True
    )
    offering_unit_id: Mapped[int] = mapped_column(
        ForeignKey("offering_units.id"), primary_key=True, index=True
    )
    classification_id: Mapped[int] = mapped_column(ForeignKey("classifications.id"))
    sort: Mapped[int] = mapped_column(Integer, default=0)


class CourseTargetGrade(Base):
    """과목 대상 학년. 한 과목에 여러 행. 0 은 전 학년."""

    __tablename__ = "course_target_grades"

    course_id: Mapped[int] = mapped_column(
        ForeignKey("courses.id", ondelete="CASCADE"), primary_key=True
    )
    grade: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=False)


class CourseProfessor(Base):
    """강의 교수자. 여러 교수가 함께 가르치면 여러 행."""

    __tablename__ = "course_professor"

    course_id: Mapped[int] = mapped_column(
        ForeignKey("courses.id", ondelete="CASCADE"), primary_key=True
    )
    professor_id: Mapped[int] = mapped_column(ForeignKey("professors.id"), primary_key=True)


class CourseGradeQuota(Base):
    """과목의 학년 정원. 0 이면 학년 정원 없음."""

    __tablename__ = "course_grade_quotas"

    course_id: Mapped[int] = mapped_column(
        ForeignKey("courses.id", ondelete="CASCADE"), primary_key=True
    )
    grade: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=False)
    quota: Mapped[int]


class CourseTime(Base):
    """과목의 수업 시간과 강의실. 한 칸(요일, 교시)에 한 줄. day 는 0 = 월 ... 5 = 토."""

    __tablename__ = "course_times"

    course_id: Mapped[int] = mapped_column(
        ForeignKey("courses.id", ondelete="CASCADE"), primary_key=True
    )
    day: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=False)
    period: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=False)
    classroom_id: Mapped[int | None] = mapped_column(ForeignKey("classrooms.id"))


class Bid(Base):
    """신청 기록 하나."""

    __tablename__ = "bids"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=False)
    course_id: Mapped[int] = mapped_column(ForeignKey("courses.id"), index=True)
    grade: Mapped[int]
    is_in_major: Mapped[bool] = mapped_column(Boolean)
    mileage: Mapped[int]
    requested: Mapped[int]
    is_graduate: Mapped[bool] = mapped_column(Boolean)
    is_first: Mapped[bool] = mapped_column(Boolean)
    is_registered: Mapped[bool] = mapped_column(Boolean)
    credit_completion_rate: Mapped[float] = mapped_column(Float)
    earned_bef_per_allowed: Mapped[float] = mapped_column(Float)
