"""2~4단계에서 고른 과목, 영역, 시간 조건과 우선순위."""

from datetime import datetime

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Integer,
    String,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from libs.database import Base


class SemesterCourse(Base):
    """2단계에서 고른 과목. 한 학기에 학정 번호 하나당 한 줄.

    level 이 excluded 이면 듣고 싶지 않은 과목이다. 영역을 채울 때 이 과목은 넣지 않는다.
    """

    __tablename__ = "semester_courses"
    __table_args__ = (
        CheckConstraint("level IN ('required', 'wanted', 'optional', 'excluded')", name="level"),
    )

    user_id: Mapped[str] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    semester: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=False)
    # 과목 번호 (course_codes.id, 학정 번호)
    course_code_id: Mapped[int] = mapped_column(ForeignKey("course_codes.id"), primary_key=True)
    title: Mapped[str] = mapped_column(String(200))
    level: Mapped[str] = mapped_column(String(8))
    is_retake: Mapped[bool] = mapped_column(Boolean, default=False)
    sort: Mapped[int] = mapped_column(Integer, default=0)


class SemesterArea(Base):
    """2단계에서 고른 영역: 과목은 정하지 않았지만 이 이수구분에서 몇 과목을 들을지.

    area 는 이수구분 약칭(예: 대교, 전선). 전공 이수구분은 내 전공 학과가 연 과목만 뜻한다.
    """

    __tablename__ = "semester_areas"
    __table_args__ = (CheckConstraint("count BETWEEN 1 AND 6", name="count"),)

    user_id: Mapped[str] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    semester: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=False)
    area: Mapped[str] = mapped_column(String(20), primary_key=True)
    count: Mapped[int] = mapped_column(Integer)
    sort: Mapped[int] = mapped_column(Integer, default=0)


class SemesterPreference(Base):
    """3단계 시간 조건과 4단계 우선순위. 한 학기에 한 줄.

    time_slots 는 [{"day": 0~5, "period": 1~12, "kind": "blocked" | "avoid" | "prefer"}].
    blocked 는 수업 불가(꼭 비움), avoid 는 피하고 싶음, prefer 는 좋음.
    free_days 는 공강으로 비우고 싶은 요일 번호 목록 (0 = 월 ... 5 = 토).
    """

    __tablename__ = "semester_preferences"
    __table_args__ = (
        CheckConstraint("max_classes_per_day BETWEEN 1 AND 8", name="max_classes_per_day"),
        CheckConstraint("max_consecutive BETWEEN 1 AND 6", name="max_consecutive"),
        CheckConstraint("allocation IN ('top_first', 'balanced')", name="allocation"),
        CheckConstraint("anchor IN ('front', 'back')", name="anchor"),
    )

    user_id: Mapped[str] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    semester: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=False)
    time_slots: Mapped[list] = mapped_column(JSON, default=list)
    free_days: Mapped[list] = mapped_column(JSON, default=list)
    keep_meal_time: Mapped[bool] = mapped_column(Boolean, default=False)
    # 하루 최대 수업 수. 비면 제한 없음
    max_classes_per_day: Mapped[int | None] = mapped_column(Integer)
    # 연강 제한 (연속 수업 교시 수). 비면 제한 없음
    max_consecutive: Mapped[int | None] = mapped_column(Integer)
    # 4단계: 중요한 순서 (engine Priority 값). 비면 엔진 기본 순서
    priorities: Mapped[list] = mapped_column(JSON, default=list, server_default="[]")
    # 4단계: 수업을 모으고 싶은 캠퍼스 쪽 (engine Anchor 값: front, back). 비면 어디든
    anchor: Mapped[str | None] = mapped_column(String(8))
    # 4단계: 마일리지 배분 경향 (engine AllocationStyle 값)
    allocation: Mapped[str] = mapped_column(
        String(16), default="top_first", server_default="top_first"
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )
