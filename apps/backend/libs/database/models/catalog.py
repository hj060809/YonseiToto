"""편람: 단과대학, 학과, 마일리지 총량·졸업 학점 규칙, 건물, 강의실, 기준 위치, 학기별 과목과 분반.

소속·시설 표는 crawl/csv/ 의 CSV 에 있고 `python -m apps.cli load-catalog` 로 채운다.
과목 표(semesters ~ course_times)는 `python -m apps.cli load-classes` 로 채운다.

    course_codes   학정 번호 (학기와 상관없는 과목 번호)
    courses        학기별 과목. (학기, 학정 번호, 분반, 실습 분반) 하나에 한 줄

번호는 한 번 붙이면 바꾸지 않는다. 저장한 마일리지 모델(libs/bet 의 pretrained)이
이 번호를 기억한다.
engine 에 넘기는 값과 표의 대응
    course_code     course_codes.id (= courses.course_code_id)
    division        courses.division
    classification  course_offerings.classification_id (sort 0, 대표)
    departure       course_offerings.offering_unit_id (sort 0, 대표)
    college         개설 단위의 단과대학 (colleges.sort + 1, 단과대학이 없으면 0)

offering_units.department_id 가 학생이 고르는 학과(departments)와 이어 준다.
엔진 요청의 majorDepartments 에는 offering_units.id 를 넣는다.
열 이름은 Postgres(Supabase)에서 따옴표 없이 쓸 수 있게 snake_case 다.

내용은 git 에 넣은 로컬 SQLite 파일(data/yonpick.db)에 있다.
Supabase 로 옮길 때는 `python -m apps.cli push`.
마일리지 신청 기록(bids)은 libs/database/models/mileage.py 에 있다.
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
from sqlalchemy.orm import Mapped, mapped_column, relationship

from libs.database import Base


class College(Base):
    """단과대학. id 는 'engineering' 처럼 화면과 API 에서 쓰는 고정 문자열."""

    __tablename__ = "colleges"

    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    name: Mapped[str] = mapped_column(String(64), unique=True)
    # 화면에 보이는 순서 (crawl/departments.csv 순서)
    sort: Mapped[int] = mapped_column(Integer)

    departments: Mapped[list["Department"]] = relationship(
        back_populates="college", order_by="Department.sort"
    )


class Department(Base):
    """학생이 소속될 수 있는 학과(또는 학부 안의 전공). id 는 'cas' 처럼 고정 문자열."""

    __tablename__ = "departments"

    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    college_id: Mapped[str] = mapped_column(ForeignKey("colleges.id"), index=True)
    name: Mapped[str] = mapped_column(String(64))
    sort: Mapped[int] = mapped_column(Integer)

    college: Mapped[College] = relationship(back_populates="departments")


_ONE_SCOPE = "(college_id IS NULL) <> (department_id IS NULL)"


class BudgetRule(Base):
    """마일리지 총량 규칙 한 줄. college_id 와 department_id 중 하나만 있다.

    고르는 법: 학과 규칙이 있으면 학과 규칙, 없으면 단과대학 규칙 중에서
    입학 연도와 학년이 '시작' 이상인 줄을 남기고 (admission_year_from, grade_from) 이 가장 큰 줄.
    비어 있는 시작(None)은 '처음부터'.
    """

    __tablename__ = "budget_rules"
    __table_args__ = (CheckConstraint(_ONE_SCOPE, name="one_scope"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    college_id: Mapped[str | None] = mapped_column(ForeignKey("colleges.id"), index=True)
    department_id: Mapped[str | None] = mapped_column(ForeignKey("departments.id"), index=True)
    admission_year_from: Mapped[int | None]
    grade_from: Mapped[int | None]
    budget: Mapped[int]


class GraduationRule(Base):
    """졸업 학점 규칙 한 줄. 고르는 법은 BudgetRule 과 같다 (학년 없이 입학 연도만)."""

    __tablename__ = "graduation_rules"
    __table_args__ = (CheckConstraint(_ONE_SCOPE, name="one_scope"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    college_id: Mapped[str | None] = mapped_column(ForeignKey("colleges.id"), index=True)
    department_id: Mapped[str | None] = mapped_column(ForeignKey("departments.id"), index=True)
    admission_year_from: Mapped[int | None]
    credits: Mapped[int]


class Building(Base):
    """건물. id 는 '캠퍼스-건물 번호' (예: sc-212). 학교 캠퍼스맵의 번호."""

    __tablename__ = "buildings"

    id: Mapped[str] = mapped_column(String(16), primary_key=True)
    name: Mapped[str] = mapped_column(String(64))
    campus: Mapped[str] = mapped_column(String(8))
    latitude: Mapped[float] = mapped_column(Float)
    longitude: Mapped[float] = mapped_column(Float)


class Classroom(Base):
    """강의실. room 은 호수 (예: 301, B105). name 은 화면 표시용 (예: 대우관 301).

    온라인 수업은 건물 없는 강의실 하나로 둔다 (building_id 가 비고, room·name 이 원본 표기.
    예: 동영상콘텐츠, 동영상(중복수강불가), 실시간온라인).
    건물 위치를 모르는 곳 (체육 시설, 윤주용홀 등) 도 building_id 를 비우고 원본 이름을 둔다.
    """

    __tablename__ = "classrooms"
    __table_args__ = (UniqueConstraint("building_id", "room"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    building_id: Mapped[str | None] = mapped_column(ForeignKey("buildings.id"), index=True)
    room: Mapped[str] = mapped_column(String(32))
    name: Mapped[str] = mapped_column(String(80))
    # 이 강의실의 수업 시간은 다른 수업과 겹쳐도 수강신청이 된다
    # (동영상콘텐츠, 동영상(중복수강가능))
    allows_overlap: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false())


class Anchor(Base):
    """기준 위치 (정문, 동문 등). 두 캠퍼스에 같은 이름이 있어 campus 로 나눈다."""

    __tablename__ = "anchors"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    campus: Mapped[str] = mapped_column(String(8))
    name: Mapped[str] = mapped_column(String(32))
    latitude: Mapped[float] = mapped_column(Float)
    longitude: Mapped[float] = mapped_column(Float)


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
