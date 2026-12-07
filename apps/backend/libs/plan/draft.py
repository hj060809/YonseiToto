"""시간표 후보에서 골라 직접 고치는 시간표 (semester_timetables).

한 사람이 한 학기에 MAX_TIMETABLES 개까지 만든다. 시간표마다 마일리지도 따로 저장한다.

    list_for   이번 학기 시간표들 (최근에 고친 것부터)
    get        내 시간표 하나. 없거나 남의 것이면 NOT_FOUND
    preview    저장하지 않고 점검만 한 시간표 (후보를 고른 뒤 편집 화면을 나가기 전까지)
    create     새 시간표를 만든다. 분반 구성이 같은 시간표가 있으면 새로 만들지 않고 그것을 쓴다
    save       분반 목록을 점검하고 저장한다. confirm 이면 마일리지 배분 단계로 넘긴 것으로 표시
    rename     이름 바꾸기
    delete     지우기
    details    저장한 분반을 화면에 보여 줄 값 (과목 이름, 강의 시간 등) 으로
    divisions  한 과목의 분반들 (분반을 바꾸거나 과목을 더할 때)

강의 시간은 시간표 후보와 같은 곳(request.load_sections)에서 가져온다.
"""

import re
from dataclasses import dataclass
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from libs.db.models import SemesterTimetable, User
from libs.exceptions import BusinessException
from libs.plan import courses as plan
from libs.plan import request as engine_request

SOURCES = ("required", "wanted", "optional", "area", "filler", "manual")
MAX_SECTIONS = 12
MAX_CANDIDATE = 20
MAX_TIMETABLES = 5
MAX_NAME = 40
DAYS = "월화수목금토"


@dataclass
class Entry:
    course_code_id: int
    division: int
    # SOURCES 중 하나
    source: str = "manual"
    # 실습 분반 (없으면 0)
    practice_division: int = 0

    @property
    def key(self) -> tuple[int, int, int]:
        return self.course_code_id, self.division, self.practice_division


def key_of(x: dict) -> tuple[int, int, int]:
    """저장한 시간표 분반 (semester_timetables.sections 의 한 항목) → (학정 번호, 분반, 실습 분반).
    실습 분반을 두기 전에 저장한 항목은 실습 분반이 없어 0 으로 본다."""
    return x["course_code_id"], x["division"], x.get("practice_division", 0)


@dataclass
class Shown:
    """화면에 보여 줄 분반 하나."""

    entry: Entry
    section: object  # engine Section
    title: str
    detail: engine_request.Detail | None = None


async def list_for(db: AsyncSession, user: User) -> list[SemesterTimetable]:
    return list(
        (
            await db.scalars(
                select(SemesterTimetable)
                .where(
                    SemesterTimetable.user_id == user.id,
                    SemesterTimetable.semester == plan.current_semester_number(),
                )
                .order_by(SemesterTimetable.updated_at.desc(), SemesterTimetable.id.desc())
            )
        ).all()
    )


async def get(db: AsyncSession, user: User, timetable_id: int) -> SemesterTimetable:
    row = await db.get(SemesterTimetable, timetable_id)
    if row is None or row.user_id != user.id or row.semester != plan.current_semester_number():
        raise BusinessException("시간표를 찾을 수 없어요.", "TIMETABLE_NOT_FOUND")
    return row


def entries_of(row: SemesterTimetable | None) -> list[Entry]:
    if row is None:
        return []
    return [
        Entry(e["course_code_id"], e["division"], e.get("source", "manual"), key_of(e)[2])
        for e in row.sections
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
        Shown(e, by_key[k], loaded.titles.get(k, str(e.course_code_id)), loaded.details.get(k))
        for e in entries
        if (k := e.key) in by_key
    ]


async def divisions(db: AsyncSession, course_code_id: int) -> list[Shown]:
    loaded = await _loaded(db)
    found = sorted(
        (s for s in loaded.sections if s.course_code == course_code_id),
        key=lambda s: (s.division, s.practice_division),
    )
    return [
        Shown(
            Entry(s.course_code, s.division, practice_division=s.practice_division),
            s,
            loaded.titles.get(s.key, str(s.course_code)),
            loaded.details.get(s.key),
        )
        for s in found
    ]


def _slot(t) -> str:
    return f"{DAYS[t.day]} {t.period}교시"


async def _check(
    db: AsyncSession, entries: list[Entry], candidate: int | None, confirm: bool
) -> None:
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
    # 시간 겹침만 막는다. 같은 날 다른 캠퍼스 수업은 엔진 추천에서만 빼고,
    # 직접 고칠 때는 넣을 수 있다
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


def _plain(entries: list[Entry]) -> list[dict]:
    return [
        {
            "course_code_id": e.course_code_id,
            "division": e.division,
            "practice_division": e.practice_division,
            "source": e.source,
        }
        for e in entries
    ]


def _clean_name(name: str) -> str:
    name = name.strip()
    if not name:
        raise BusinessException("이름을 적어 주세요.", "EMPTY_NAME")
    if len(name) > MAX_NAME:
        raise BusinessException(f"이름은 {MAX_NAME}자까지예요.", "NAME_TOO_LONG")
    return name


def _keys(sections) -> set[tuple[int, int, int]]:
    return {key_of(x) for x in sections}


async def _rows(db: AsyncSession, user: User) -> list[SemesterTimetable]:
    return list(
        (
            await db.scalars(
                select(SemesterTimetable)
                .where(
                    SemesterTimetable.user_id == user.id,
                    SemesterTimetable.semester == plan.current_semester_number(),
                )
                .order_by(SemesterTimetable.id)
            )
        ).all()
    )


def _next_name(rows: list[SemesterTimetable]) -> str:
    # 내 시간표 안에서 비어 있는 가장 작은 번호: 1안, 2안, ... (후보 번호와 상관없다)
    names = {r.name for r in rows}
    return next(
        f"{i}안" for i in range(1, MAX_TIMETABLES + len(names) + 2) if f"{i}안" not in names
    )


async def preview(
    db: AsyncSession, user: User, entries: list[Entry], candidate: int | None
) -> SemesterTimetable:
    """저장하지 않는 시간표. 후보를 고른 뒤 편집 화면을 나갈 때 create 로 저장한다.
    id 는 0, 이름은 저장하면 붙을 이름이다."""
    await _check(db, entries, candidate, confirm=False)
    now = datetime.now(UTC)
    return SemesterTimetable(
        id=0,
        user_id=user.id,
        semester=plan.current_semester_number(),
        name=_next_name(await _rows(db, user)),
        sections=_plain(entries),
        candidate=candidate,
        confirmed=False,
        created_at=now,
        updated_at=now,
    )


async def create(
    db: AsyncSession,
    user: User,
    entries: list[Entry],
    candidate: int | None,
    confirm: bool = False,
) -> SemesterTimetable:
    rows = await _rows(db, user)
    # 분반 구성이 같은 시간표가 이미 있으면 새로 만들지 않는다 (같은 후보를 두 번 골랐을 때)
    same = next((r for r in rows if _keys(r.sections or []) == _keys(_plain(entries))), None)
    if same is not None:
        return await save(db, user, same.id, entries, confirm or same.confirmed)
    if len(rows) >= MAX_TIMETABLES:
        raise BusinessException(
            f"시간표는 {MAX_TIMETABLES}개까지 만들 수 있어요. 안 쓰는 시간표를 지워 주세요.",
            "TOO_MANY_TIMETABLES",
        )
    await _check(db, entries, candidate, confirm)
    row = SemesterTimetable(
        user_id=user.id,
        semester=plan.current_semester_number(),
        name=_next_name(rows),
        sections=_plain(entries),
        candidate=candidate,
        confirmed=confirm,
    )
    db.add(row)
    await db.flush()
    # updated_at 은 DB 가 정하므로 다시 읽어 둔다 (나중에 읽으면 비동기 세션에서 오류)
    await db.refresh(row)
    return row


async def save(
    db: AsyncSession,
    user: User,
    timetable_id: int,
    entries: list[Entry],
    confirm: bool,
) -> SemesterTimetable:
    row = await get(db, user, timetable_id)
    await _check(db, entries, None, confirm)
    # 6단계에서 정한 마일리지는 과목 구성이 그대로일 때만 둔다.
    # 배분은 시간표 전체를 보고 정하므로 과목이 하나라도 바뀌면 모두 지우고 새 추천에서 시작한다.
    old = row.sections or []
    same = {key_of(x) for x in old} == {e.key for e in entries}
    mileage = {key_of(x): x["mileage"] for x in old if x.get("mileage") is not None} if same else {}
    row.sections = [
        x | ({"mileage": mileage[k]} if (k := key_of(x)) in mileage else {})
        for x in _plain(entries)
    ]
    row.confirmed = confirm
    await db.flush()
    # updated_at 은 DB 가 정하므로 다시 읽어 둔다 (나중에 읽으면 비동기 세션에서 오류)
    await db.refresh(row)
    return row


async def rename(db: AsyncSession, user: User, timetable_id: int, name: str) -> SemesterTimetable:
    row = await get(db, user, timetable_id)
    row.name = _clean_name(name)
    await db.flush()
    # updated_at 은 DB 가 정하므로 다시 읽어 둔다 (나중에 읽으면 비동기 세션에서 오류)
    await db.refresh(row)
    return row


AUTO_NAME = re.compile(r"^\d+안$")


async def delete(db: AsyncSession, user: User, timetable_id: int) -> None:
    """지운다. 남은 시간표 중 이름을 바꾸지 않은 것(N안)은
    만든 순서대로 1안, 2안 ... 으로 다시 붙인다."""
    await db.delete(await get(db, user, timetable_id))
    await db.flush()
    rows = await _rows(db, user)
    taken = {r.name for r in rows if not AUTO_NAME.match(r.name)}
    numbers = (f"{i}안" for i in range(1, len(rows) + len(taken) + 2) if f"{i}안" not in taken)
    for r in rows:
        if AUTO_NAME.match(r.name):
            r.name = next(numbers)
    await db.flush()
