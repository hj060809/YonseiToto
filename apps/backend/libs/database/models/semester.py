"""학기마다 적는 이번 학기 정보."""

from datetime import datetime

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Integer,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from libs.database import Base


class SemesterStatus(Base):
    """학기마다 적는 이번 학기 정보. 학년 말고는 비워도 된다 (비우면 엔진이 기준 학생 값을 쓴다).

    semester 는 engine 과 같은 학기 번호: 연도 × 2 − 1 (1학기), 연도 × 2 (2학기).
    """

    __tablename__ = "semester_statuses"
    __table_args__ = (
        CheckConstraint("earned_credits BETWEEN 0 AND 300", name="earned_credits"),
        CheckConstraint("prev_earned_credits BETWEEN 0 AND 40", name="prev_earned_credits"),
        CheckConstraint("prev_allowed_credits BETWEEN 1 AND 40", name="prev_allowed_credits"),
    )

    user_id: Mapped[str] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    semester: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=False)
    # 학년과 졸업·수료 신청은 내 정보(profiles)에 있다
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
