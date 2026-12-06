"""소속 정보와 학교 시설: 단과대학, 학과, 마일리지 총량·졸업 학점 규칙, 건물, 강의실, 기준 위치.

내용은 crawl/ 의 CSV 에 있고 `python -m libs.catalog.load` 로 채운다.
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

from libs.db.base import Base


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
