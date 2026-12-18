"""교수 선호도 (timetable.rating) 의 입력: 지난 마일리지 신청 기록을 분반마다 모은다.

계산은 신청 기록이 바뀔 때만 다시 한다 (신청 기록 수와 가장 큰 번호로 알아챈다).
"""

from collections import defaultdict

from sqlalchemy import case, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from timetable import rating

from libs.database.models.catalog import Classroom, Course, CourseProfessor, CourseTime
from libs.database.models.mileage import Bid

_cache: dict = {"stamp": None, "scores": {}}


async def professor_scores(db: AsyncSession) -> dict[int, float]:
    """교수 번호 → 선호도 (0~1)."""
    stamp = tuple((await db.execute(select(func.count(Bid.id), func.max(Bid.id)))).one())
    if _cache["stamp"] != stamp:
        _cache.update(stamp=stamp, scores=rating.professor_scores(await _records(db)))
    return _cache["scores"]


async def _records(db: AsyncSession) -> list[rating.SectionRecord]:
    """신청자와 교수가 있고 정원이 있는 분반마다 신청 결과."""
    high = case((Bid.mileage >= Course.max_mileage * rating.HIGH_SHARE, 1), else_=0)
    applied = {
        course_id: (n, high_count or 0)
        for course_id, n, high_count in (
            await db.execute(
                select(Bid.course_id, func.count(Bid.id), func.sum(high))
                .join(Course, Course.id == Bid.course_id)
                .group_by(Bid.course_id)
            )
        ).all()
    }
    teachers: dict[int, list[int]] = defaultdict(list)
    for course_id, professor_id in (
        await db.execute(select(CourseProfessor.course_id, CourseProfessor.professor_id))
    ).all():
        teachers[course_id].append(professor_id)
    slots: dict[int, list] = defaultdict(list)
    for course_id, day, period, overlap in (
        await db.execute(
            select(
                CourseTime.course_id, CourseTime.day, CourseTime.period, Classroom.allows_overlap
            ).outerjoin(Classroom, Classroom.id == CourseTime.classroom_id)
        )
    ).all():
        slots[course_id].append((day, period, bool(overlap)))
    courses = (
        await db.execute(
            select(Course.id, Course.semester, Course.course_code_id, Course.capacity).where(
                Course.capacity > 0
            )
        )
    ).all()
    return [
        rating.SectionRecord(
            group=(c.semester, c.course_code_id),
            professors=tuple(teachers[c.id]),
            applicants=applied[c.id][0],
            high=applied[c.id][1],
            capacity=c.capacity,
            times=tuple(slots.get(c.id, [])),
        )
        for c in courses
        if c.id in applied and teachers.get(c.id)
    ]
