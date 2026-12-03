"""학생이 고르는 소속 정보: 단과대학, 학과, 마일리지 총량 규칙.

내용은 libs/catalog/seed.py 에 있고 `python -m libs.catalog.load` 로 채운다.
"""

from sqlalchemy import CheckConstraint, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from libs.db.base import Base


class College(Base):
    """단과대학. id 는 'engineering' 처럼 화면과 API 에서 쓰는 고정 문자열."""

    __tablename__ = "colleges"

    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    name: Mapped[str] = mapped_column(String(64), unique=True)
    sort: Mapped[int] = mapped_column(Integer)

    departments: Mapped[list["Department"]] = relationship(
        back_populates="college", order_by="Department.sort"
    )


class Department(Base):
    """학생이 소속될 수 있는 학과(또는 학부 안의 전공)."""

    __tablename__ = "departments"

    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    college_id: Mapped[str] = mapped_column(ForeignKey("colleges.id"), index=True)
    name: Mapped[str] = mapped_column(String(64))
    sort: Mapped[int] = mapped_column(Integer)
    # 학과 코드를 왜 그렇게 맞췄는지, 또는 왜 못 맞췄는지
    note: Mapped[str] = mapped_column(Text, default="")

    college: Mapped[College] = relationship(back_populates="departments")


class BudgetRule(Base):
    """마일리지 총량 규칙 한 줄. 비어 있는 범위(None)는 '제한 없음'.

    고르는 순서: 학과 규칙이 단과대학 규칙보다 먼저, 같은 단계에서는 priority 가 작은 것부터.
    처음 맞는 규칙의 budget 을 쓴다.
    """

    __tablename__ = "budget_rules"
    __table_args__ = (
        CheckConstraint("(college_id IS NULL) <> (department_id IS NULL)", name="one_scope"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    college_id: Mapped[str | None] = mapped_column(ForeignKey("colleges.id"), index=True)
    department_id: Mapped[str | None] = mapped_column(ForeignKey("departments.id"), index=True)
    admission_year_from: Mapped[int | None]
    admission_year_to: Mapped[int | None]
    grade_from: Mapped[int | None]
    grade_to: Mapped[int | None]
    budget: Mapped[int]
    reason: Mapped[str] = mapped_column(Text)
    source: Mapped[str] = mapped_column(String(64))
    priority: Mapped[int]


class GraduationRule(Base):
    """졸업학점 규칙 한 줄. 고르는 순서는 BudgetRule 과 같다. credits 가 None 이면 편람에 없음."""

    __tablename__ = "graduation_rules"
    __table_args__ = (
        CheckConstraint("(college_id IS NULL) <> (department_id IS NULL)", name="one_scope"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    college_id: Mapped[str | None] = mapped_column(ForeignKey("colleges.id"), index=True)
    department_id: Mapped[str | None] = mapped_column(ForeignKey("departments.id"), index=True)
    admission_year_from: Mapped[int | None]
    admission_year_to: Mapped[int | None]
    credits: Mapped[int | None]
    reason: Mapped[str] = mapped_column(Text)
    source: Mapped[str] = mapped_column(String(64))
    priority: Mapped[int]
