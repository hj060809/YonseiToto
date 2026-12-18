"""저장한 시간표."""

from datetime import datetime

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from libs.database import Base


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
