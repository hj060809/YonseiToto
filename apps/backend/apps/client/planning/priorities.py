"""4단계 우선순위: 무엇을 중요하게 볼지 순서, 수업을 모을 캠퍼스 쪽, 마일리지 배분 경향.

값은 timetable.input 의 Priority, AllocationStyle 과 같다.
처음 여는 학기에는 지난 학기 값을 미리 채운다.
"""

from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from apps.client.planning.courses import current_semester_number
from libs.database.models.account import User
from libs.database.models.planning import SemesterPreference
from libs.database.models.semester import SemesterStatus
from libs.graphql import BusinessException

# 엔진 기본 순서
PRIORITIES = ("admission", "rating", "location", "time", "free_day")
ALLOCATIONS = ("top_first", "balanced")
# 지금 화면은 앞, 뒤만 고른다 (engine 은 left, right 도 받는다)
ANCHORS = ("front", "back")
DEFAULT_ALLOCATION = "top_first"


@dataclass(frozen=True)
class PriorityPlan:
    priorities: list[str]
    allocation: str
    anchor: str | None = None


def _complete(order: list[str]) -> list[str]:
    """저장한 순서에 빠진 항목이 있으면 기본 순서대로 뒤에 붙인다."""
    known = [p for p in order if p in PRIORITIES]
    return known + [p for p in PRIORITIES if p not in known]


async def load(db: AsyncSession, user: User) -> tuple[PriorityPlan, bool]:
    """(이번 학기 값, 지난 학기 값을 가져왔는가). 아무것도 없으면 기본값."""
    number = current_semester_number()
    row = await db.get(SemesterPreference, (user.id, number))
    from_previous = False
    if row is None or not row.priorities:
        earlier = await db.scalars(
            select(SemesterPreference)
            .where(SemesterPreference.user_id == user.id, SemesterPreference.semester < number)
            .order_by(SemesterPreference.semester.desc())
        )
        previous = next((r for r in earlier if r.priorities), None)
        if previous is not None:
            row, from_previous = previous, True
    if row is None or not row.priorities:
        return PriorityPlan(list(PRIORITIES), DEFAULT_ALLOCATION), False
    return PriorityPlan(_complete(row.priorities), row.allocation, row.anchor), from_previous


async def save(db: AsyncSession, user: User, plan: PriorityPlan) -> None:
    """이번 학기 우선순위를 저장한다. 3단계 시간 조건은 그대로 둔다."""
    number = current_semester_number()
    if await db.get(SemesterStatus, (user.id, number)) is None:
        raise BusinessException("이번 학기 정보를 먼저 저장해 주세요.", "NO_SEMESTER_STATUS")
    if sorted(plan.priorities) != sorted(PRIORITIES):
        raise BusinessException("중요한 순서를 다시 정해 주세요.", "INVALID_PRIORITIES")
    if plan.allocation not in ALLOCATIONS:
        raise BusinessException("배분 방식을 다시 골라 주세요.", "INVALID_ALLOCATION")
    if plan.anchor is not None and plan.anchor not in ANCHORS:
        raise BusinessException("위치를 다시 골라 주세요.", "INVALID_ANCHOR")
    row = await db.get(SemesterPreference, (user.id, number))
    if row is None:
        row = SemesterPreference(user_id=user.id, semester=number, time_slots=[], free_days=[])
        db.add(row)
    row.priorities = list(plan.priorities)
    row.allocation = plan.allocation
    row.anchor = plan.anchor
    await db.flush()
