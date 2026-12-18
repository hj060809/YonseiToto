"""3단계 시간 조건: 수업 불가·피하고 싶음·좋음 시간, 공강 요일, 점심, 하루 최대 수업, 연강.

처음 여는 학기에는 지난 학기에 저장한 값을 미리 채운다. 생활 패턴은 잘 안 바뀌어서다.
"""

from dataclasses import dataclass, field

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from apps.client.planning.courses import current_semester_number
from libs.database.models.account import User
from libs.database.models.planning import SemesterPreference
from libs.database.models.semester import SemesterStatus
from libs.graphql import BusinessException

DAYS = 6  # 월(0) ~ 토(5). timetable.input 과 같다
PERIODS = 12  # 1 ~ 12교시
MEAL_PERIODS = (4, 5)  # engine 의 식사 시간 교시 (12시, 13시)
KINDS = ("blocked", "avoid", "prefer")
MAX_CLASSES_PER_DAY = 8
MAX_CONSECUTIVE = 6


@dataclass(frozen=True)
class Slot:
    day: int
    period: int
    kind: str


@dataclass
class TimePlan:
    slots: list[Slot] = field(default_factory=list)
    free_days: list[int] = field(default_factory=list)
    keep_meal_time: bool = False
    max_classes_per_day: int | None = None
    max_consecutive: int | None = None


def _from_row(row: SemesterPreference) -> TimePlan:
    return TimePlan(
        slots=[Slot(s["day"], s["period"], s["kind"]) for s in row.time_slots or []],
        free_days=list(row.free_days or []),
        keep_meal_time=row.keep_meal_time,
        max_classes_per_day=row.max_classes_per_day,
        max_consecutive=row.max_consecutive,
    )


async def load(db: AsyncSession, user: User) -> tuple[TimePlan | None, bool]:
    """(이번 학기 값, 지난 학기 값을 가져왔는가). 아무것도 없으면 (None, False)."""
    number = current_semester_number()
    row = await db.get(SemesterPreference, (user.id, number))
    if row is not None:
        return _from_row(row), False
    previous = await db.scalar(
        select(SemesterPreference)
        .where(SemesterPreference.user_id == user.id, SemesterPreference.semester < number)
        .order_by(SemesterPreference.semester.desc())
        .limit(1)
    )
    return (_from_row(previous), True) if previous is not None else (None, False)


def _check(plan: TimePlan) -> None:
    seen = set()
    for s in plan.slots:
        if not (0 <= s.day < DAYS and 1 <= s.period <= PERIODS) or s.kind not in KINDS:
            raise BusinessException("시간 칸을 다시 골라 주세요.", "INVALID_SLOT")
        if (s.day, s.period) in seen:
            raise BusinessException("같은 시간 칸이 두 번 있어요.", "DUPLICATE_SLOT")
        seen.add((s.day, s.period))
    if len(set(plan.free_days)) != len(plan.free_days) or any(
        not 0 <= d < DAYS for d in plan.free_days
    ):
        raise BusinessException("공강 요일을 다시 골라 주세요.", "INVALID_FREE_DAY")
    if len(plan.free_days) >= 5:
        raise BusinessException("공강은 네 요일까지 고를 수 있어요.", "TOO_MANY_FREE_DAYS")
    if plan.max_classes_per_day is not None and not (
        1 <= plan.max_classes_per_day <= MAX_CLASSES_PER_DAY
    ):
        raise BusinessException("하루 최대 수업 수를 다시 골라 주세요.", "INVALID_MAX_CLASSES")
    if plan.max_consecutive is not None and not 1 <= plan.max_consecutive <= MAX_CONSECUTIVE:
        raise BusinessException("연강 제한을 다시 골라 주세요.", "INVALID_MAX_CONSECUTIVE")


async def save(db: AsyncSession, user: User, plan: TimePlan) -> None:
    """이번 학기 시간 조건을 통째로 바꾼다. 1단계(이번 학기 정보)를 저장한 뒤에만 된다."""
    number = current_semester_number()
    if await db.get(SemesterStatus, (user.id, number)) is None:
        raise BusinessException("이번 학기 정보를 먼저 저장해 주세요.", "NO_SEMESTER_STATUS")
    _check(plan)
    row = await db.get(SemesterPreference, (user.id, number))
    if row is None:
        row = SemesterPreference(user_id=user.id, semester=number)
        db.add(row)
    order = {k: i for i, k in enumerate(KINDS)}
    row.time_slots = [
        {"day": s.day, "period": s.period, "kind": s.kind}
        for s in sorted(plan.slots, key=lambda s: (order[s.kind], s.day, s.period))
    ]
    row.free_days = sorted(plan.free_days)
    row.keep_meal_time = plan.keep_meal_time
    row.max_classes_per_day = plan.max_classes_per_day
    row.max_consecutive = plan.max_consecutive
    await db.flush()
