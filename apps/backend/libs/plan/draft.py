"""시간표 후보에서 골라 직접 고치는 시간표 (semester_timetables).

    load       이번 학기에 고치던 시간표. 없으면 None
    save       분반 목록을 점검하고 저장한다. confirm 이면 마일리지 배분 단계로 넘긴 것으로 표시
    details    저장한 분반을 화면에 보여 줄 값 (과목 이름, 강의 시간 등) 으로
    divisions  한 과목의 분반들 (분반을 바꾸거나 과목을 더할 때)

강의 시간은 시간표 후보와 같은 곳(request.load_sections)에서 가져온다.
개발 환경에서는 가짜 강의 시간이 들어 있으므로 후보와 편집 화면의 시간이 같다.
"""

from dataclasses import dataclass

from sqlalchemy.ext.asyncio import AsyncSession

from libs.db.models import SemesterTimetable, User
from libs.exceptions import BusinessException
from libs.plan import courses as plan
from libs.plan import request as engine_request

SOURCES = ("required", "wanted", "optional", "area", "filler", "manual")
MAX_SECTIONS = 12
MAX_CANDIDATE = 20
DAYS = "월화수목금토"


@dataclass
class Entry:
    course_code_id: int
    division: int
    # SOURCES 중 하나
    source: str = "manual"


@dataclass
class Shown:
    """화면에 보여 줄 분반 하나."""

    entry: Entry
    section: object  # engine Section
    title: str
    fake_time: bool


async def load(db: AsyncSession, user: User) -> SemesterTimetable | None:
    return await db.get(SemesterTimetable, (user.id, plan.current_semester_number()))


def entries_of(row: SemesterTimetable | None) -> list[Entry]:
    if row is None:
        return []
    return [
        Entry(e["course_code_id"], e["division"], e.get("source", "manual")) for e in row.sections
    ]


async def _loaded(db: AsyncSession) -> engine_request.Loaded:
    semester = await plan.reference_semester(db)
    if semester is None:
        raise BusinessException("고를 수 있는 개설 과목이 없어요.", "NO_COURSE_LIST")
    return await engine_request.load_sections(db, semester)


async def details(db: AsyncSession, entries: list[Entry]) -> list[Shown]:
    """저장한 분반을 보여 줄 값으로. 이번 학기 목록에서 사라진 분반은 뺀다."""
    if not entries:
        return []
    loaded = await _loaded(db)
    by_key = {s.key: s for s in loaded.sections}
    return [
        Shown(e, by_key[k], loaded.titles.get(k, str(e.course_code_id)), k in loaded.fake_keys)
        for e in entries
        if (k := (e.course_code_id, e.division)) in by_key
    ]


async def divisions(db: AsyncSession, course_code_id: int) -> list[Shown]:
    loaded = await _loaded(db)
    found = sorted(
        (s for s in loaded.sections if s.course_code == course_code_id), key=lambda s: s.division
    )
    return [
        Shown(
            Entry(s.course_code, s.division),
            s,
            loaded.titles.get(s.key, str(s.course_code)),
            s.key in loaded.fake_keys,
        )
        for s in found
    ]


def _slot(t) -> str:
    return f"{DAYS[t.day]} {t.period}교시"


async def save(
    db: AsyncSession,
    user: User,
    entries: list[Entry],
    candidate: int | None,
    confirm: bool,
) -> SemesterTimetable:
    if len(entries) > MAX_SECTIONS:
        raise BusinessException(f"과목은 {MAX_SECTIONS}개까지 넣을 수 있어요.", "TOO_MANY_COURSES")
    if candidate is not None and not 1 <= candidate <= MAX_CANDIDATE:
        raise BusinessException("후보 번호가 올바르지 않아요.", "INVALID_CANDIDATE")
    if confirm and not entries:
        raise BusinessException("과목을 하나 이상 넣어 주세요.", "EMPTY_TIMETABLE")
    seen: set[int] = set()
    for e in entries:
        if e.source not in SOURCES:
            raise BusinessException("과목 출처가 올바르지 않아요.", "INVALID_SOURCE")
        if e.course_code_id in seen:
            raise BusinessException("같은 과목을 두 번 넣을 수 없어요.", "DUPLICATE_COURSE")
        seen.add(e.course_code_id)

    shown = await details(db, entries)
    if len(shown) != len(entries):
        raise BusinessException("이번 학기에 열리지 않는 분반이 있어요.", "UNKNOWN_SECTION")
    taken: dict = {}
    for s in shown:
        for t in s.section.times:
            if t in taken:
                raise BusinessException(
                    f"{taken[t]}과 {s.title}의 시간이 겹쳐요 ({_slot(t)}).", "TIME_CONFLICT"
                )
            taken[t] = s.title
    credits = sum(s.section.credits for s in shown)
    if credits > plan.MAX_CREDITS_LIMIT:
        raise BusinessException(
            f"한 학기에 {plan.MAX_CREDITS_LIMIT}학점까지 넣을 수 있어요.", "TOO_MANY_CREDITS"
        )

    row = await load(db, user)
    if row is None:
        row = SemesterTimetable(user_id=user.id, semester=plan.current_semester_number())
        db.add(row)
    # 6단계에서 정한 마일리지는 같은 분반이 남아 있으면 그대로 둔다
    mileage = {
        (x["course_code_id"], x["division"]): x["mileage"]
        for x in row.sections or []
        if x.get("mileage") is not None
    }
    row.sections = [
        {"course_code_id": e.course_code_id, "division": e.division, "source": e.source}
        | (
            {"mileage": mileage[(e.course_code_id, e.division)]}
            if (e.course_code_id, e.division) in mileage
            else {}
        )
        for e in entries
    ]
    row.candidate = candidate
    row.confirmed = confirm
    await db.flush()
    return row
