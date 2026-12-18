"""공식 마일리지 신청 기록.

libs/bet_data 가 과목 표(libs/database/models/catalog.py)와 함께 읽어 마일리지 모델(bet)에 넘긴다.

번호는 한 번 붙이면 바꾸지 않는다. 저장한 마일리지 모델(libs/bet 의 pretrained)이
이 번호를 기억한다.
"""

from sqlalchemy import (
    Boolean,
    Float,
    ForeignKey,
    Integer,
)
from sqlalchemy.orm import Mapped, mapped_column

from libs.database import Base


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
