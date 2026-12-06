"""계정: 학생, 내 정보, 이번 학기 정보, 로그인 세션, 메일 인증 코드."""

from datetime import datetime
from uuid import uuid4

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from libs.db.base import Base


class User(Base):
    """학생 계정. 연세 이메일 하나에 계정 하나."""

    __tablename__ = "users"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    # 소문자로 맞춰 저장한다 (예: abc@yonsei.ac.kr)
    email: Mapped[str] = mapped_column(String(254), unique=True)
    # 메일 인증 코드를 처음 맞힌 때. 메일 인증을 붙이기 전에 만든 계정은 다음 로그인 때 채워진다
    email_verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    profile: Mapped["Profile | None"] = relationship(
        back_populates="user", cascade="all, delete-orphan", uselist=False
    )


class Profile(Base):
    """내 정보. 가입할 때 한 번 적고, 학년과 마일리지 총량은 학기마다 바꿀 수 있다."""

    __tablename__ = "profiles"
    __table_args__ = (
        CheckConstraint("grade BETWEEN 1 AND 5", name="grade"),
        CheckConstraint("mileage_budget BETWEEN 1 AND 100", name="mileage_budget"),
    )

    user_id: Mapped[str] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    department_id: Mapped[str] = mapped_column(ForeignKey("departments.id"), index=True)
    admission_year: Mapped[int] = mapped_column(Integer)
    # 5 는 '5학년 이상'
    grade: Mapped[int] = mapped_column(Integer)
    mileage_budget: Mapped[int] = mapped_column(Integer)
    # 학생이 수강편람 기준과 다르게 고쳤는가
    mileage_budget_edited: Mapped[bool] = mapped_column(Boolean, default=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    user: Mapped[User] = relationship(back_populates="profile")
    majors: Mapped[list["ProfileMajor"]] = relationship(
        cascade="all, delete-orphan", order_by="ProfileMajor.sort"
    )


class ProfileMajor(Base):
    """이중전공과 부전공."""

    __tablename__ = "profile_majors"
    __table_args__ = (CheckConstraint("kind IN ('double', 'minor')", name="kind"),)

    user_id: Mapped[str] = mapped_column(
        ForeignKey("profiles.user_id", ondelete="CASCADE"), primary_key=True
    )
    department_id: Mapped[str] = mapped_column(ForeignKey("departments.id"), primary_key=True)
    kind: Mapped[str] = mapped_column(String(8))
    sort: Mapped[int] = mapped_column(Integer, default=0)


class AuthSession(Base):
    """로그인 세션. 쿠키에는 무작위 토큰을, DB 에는 그 해시만 둔다 (DB 가 새도 토큰은 모른다)."""

    __tablename__ = "auth_sessions"

    token_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)


class EmailCode(Base):
    """메일로 보낸 6자리 인증 코드. 이메일 하나에 하나 (다시 받으면 바꾼다). 맞히면 지운다.

    DB 에는 코드의 해시만 둔다. 코드는 짧게 살고 (libs/auth/email_code.py 의 TTL),
    틀릴 수 있는 횟수도 정해져 있다.
    """

    __tablename__ = "email_codes"

    email: Mapped[str] = mapped_column(String(254), primary_key=True)
    code_hash: Mapped[str] = mapped_column(String(64))
    # sign_up(가입) 또는 log_in(로그인). 가입용 코드로 로그인할 수 없다
    purpose: Mapped[str] = mapped_column(String(16))
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    sent_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class SemesterStatus(Base):
    """학기마다 적는 이번 학기 정보. 학년 말고는 비워도 된다 (비우면 엔진이 기준 학생 값을 쓴다).

    semester 는 engine 과 같은 학기 번호: 연도 × 2 − 1 (1학기), 연도 × 2 (2학기).
    """

    __tablename__ = "semester_statuses"
    __table_args__ = (
        CheckConstraint("grade BETWEEN 1 AND 5", name="grade"),
        CheckConstraint("earned_credits BETWEEN 0 AND 300", name="earned_credits"),
        CheckConstraint("prev_earned_credits BETWEEN 0 AND 40", name="prev_earned_credits"),
        CheckConstraint("prev_allowed_credits BETWEEN 1 AND 40", name="prev_allowed_credits"),
    )

    user_id: Mapped[str] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    semester: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=False)
    grade: Mapped[int] = mapped_column(Integer)
    # 이번 학기 졸업 또는 수료 신청을 하는가
    is_graduate: Mapped[bool | None] = mapped_column(Boolean)
    # 지금까지 딴 학점 (총이수학점)
    earned_credits: Mapped[int | None] = mapped_column(Integer)
    # 직전 학기에 딴 학점
    prev_earned_credits: Mapped[int | None] = mapped_column(Integer)
    # 직전 학기에 신청할 수 있었던 최대 학점
    prev_allowed_credits: Mapped[int | None] = mapped_column(Integer)
    # 2단계에서 정한 이번 학기 최대 수강 학점
    max_credits: Mapped[int | None] = mapped_column(Integer)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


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


class SemesterTimetable(Base):
    """시간표 후보에서 골라 고치는 시간표.
    한 사람이 한 학기에 여러 개(draft.MAX_TIMETABLES 까지) 만든다.

    sections 는 [{"course_code_id": 과목 번호, "division": 분반, "source": 어디서 왔나}].
    과목 번호는 courses.id.
    6단계에서 마일리지를 저장하면 항목에 "mileage": 건 점수 가 붙는다.
    source 는 required, wanted, optional, area, filler(연픽이 채움), manual(직접 넣음).
    confirmed 가 참이면 다 고쳐서 마일리지 배분 단계로 넘긴 시간표다.
    """

    __tablename__ = "semester_timetables"
    __table_args__ = (Index("ix_semester_timetables_user_semester", "user_id", "semester"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    semester: Mapped[int] = mapped_column(Integer)
    # 목록에 보이는 이름 (예: "1안 수정")
    name: Mapped[str] = mapped_column(String(40))
    sections: Mapped[list] = mapped_column(JSON, default=list)
    # 시작한 후보 번호 (1안 = 1). 직접 처음부터 만들면 null
    candidate: Mapped[int | None] = mapped_column(Integer)
    confirmed: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )
