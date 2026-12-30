"""계정: 학생, 내 정보(전공 포함), 로그인 세션, 메일 인증 코드."""

from datetime import datetime
from uuid import uuid4

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Integer,
    String,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from libs.database import Base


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
    # 이번 학기 졸업·수료 신청. 모르면 None
    is_graduate: Mapped[bool | None] = mapped_column(Boolean)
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
