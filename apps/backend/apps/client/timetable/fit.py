"""시간표 엔진에 넘길 학생별 값 (timetable.StudentFit) 과 학점을 채울 후보 분반.

    필요도      timetable.need. 대상 학년, 학정번호 단위, 이수구분, 또래 신청, 개설 학기로 계산한다
    내 전공     내 학과(이중전공 포함)가 연 전공 이수구분 과목의 분반
    내 캠퍼스   1학년은 RC 캠퍼스(국제), 그 위 학년은 내 학과가 연 과목의 분반이 가장 많은 캠퍼스.
                학점을 채울 분반은 내 캠퍼스 분반 (강의실이 없는 분반 포함) 만 쓴다
    1학년 과목  학정 번호가 1000번대이고 분반 절반 넘게 RC 캠퍼스에서 열리는 과목.
                2학년부터는 들은 걸로 친다 (요람 대상 학년이 '전학년'이라 need.taken 은 못 거른다)
    커트라인    분반마다 시간표 학기 이전의 가장 최근 신청 기록에서, 내 집단(학년·전공 여부)의
                떨어진 사람이 건 가장 큰 마일리지. 내 집단의 신청자가 없었으면 그 분반 전체의 값

과목·신청 기록에서 모은 값은 신청 기록·분반 수가 바뀔 때만 다시 모은다.
"""

from collections import Counter, defaultdict
from dataclasses import dataclass

from sqlalchemy import case, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from timetable import input as tt
from timetable import need as needs

from apps.client.planning.courses import MAJOR_AREAS
from libs.database.models.catalog import (
    Classification,
    Course,
    CourseCode,
    CourseOffering,
    CourseTargetGrade,
)
from libs.database.models.mileage import Bid

REQUIRED_AREAS = ("전필", "전기", "MR", "학필", "학기")
GENERAL_AREAS = ("대교", "선교", "필교", "교기", "계기")
# 학점을 채울 후보 과목 수 (필요도 순). 탐색 시간이 이 수에 비례한다
FILL_LIMIT = 60
# 이보다 학점이 적은 과목(채플 0·0.5학점, RC 활동 등)은 학생이 직접 고르게 채우기에서 뺀다
MIN_FILL_CREDITS = 1
# 1학년 대부분이 RC 로 다니는 캠퍼스 (buildings.campus 값)
RC_CAMPUS = "국제"

Key = tuple[int, int, int]


@dataclass
class _Course:
    """시간표 학기의 과목 하나 (학생과 상관없는 값)."""

    target_grades: frozenset[int]
    level: int
    offerings: tuple[tuple[int, str], ...]  # (개설 단위, 이수구분)
    once_a_year: bool


@dataclass
class _History:
    courses: dict[int, _Course]  # 학정 번호 → 과목
    peers: dict[int, Counter]  # 학정 번호 → (학년, 전공자인가) → 신청 수
    cuts: dict[Key, dict]  # 분반 → (학년, 전공자인가) → 떨어진 사람의 가장 큰 마일리지 (없으면 0)


_cache: dict = {"stamp": None, "history": None}


async def student_fit(
    db: AsyncSession,
    semester: int,
    sections: list[tt.Section],
    grade: int,
    mine: list[int],
    chosen: set[int],
    campuses: dict[str, int],
) -> tuple[tt.StudentFit, list[Key]]:
    """(학생별 값, 학점을 채울 분반).

    chosen: 2단계에서 고른 과목 (채우기 후보에서 뺀다). campuses: 캠퍼스 이름 → Section.campus 번호.
    """
    history = await _history(db, semester)
    mine = set(mine)
    # 내 학과가 연 과목. 신청 기록에서 나는 이 과목의 전공자다
    offered = {code for code, c in history.courses.items() if mine & {u for u, _ in c.offerings}}
    rc = campuses.get(RC_CAMPUS)
    ours = (s.campus for s in sections if s.course_code in offered)
    home = rc if grade <= 1 else _most_common(ours)
    where: dict[int, Counter] = defaultdict(Counter)  # 학정 번호 → 캠퍼스 → 분반 수
    for s in sections:
        where[s.course_code][s.campus] += 1
    need, kinds = {}, {}
    for code, course in history.courses.items():
        kinds[code] = _kind(course, mine)
        facts = needs.CourseFacts(
            course.target_grades,
            course.level,
            kinds[code],
            _peer(history.peers.get(code, Counter()), grade, code in offered),
            course.once_a_year,
        )
        freshman = course.level == 1 and where[code][rc] * 2 > where[code].total()
        if not needs.taken(facts, grade) and not (grade >= 2 and freshman):
            need[code] = needs.need(facts, grade)
    near = [s for s in sections if home is None or s.campus in (None, home)]
    usable = {s.course_code for s in near if s.credits >= MIN_FILL_CREDITS}
    candidates = [c for c in need if c in usable and c not in chosen and kinds[c] != "other"]
    fill = set(sorted(candidates, key=need.get, reverse=True)[:FILL_LIMIT])
    fit = tt.StudentFit(
        need={s.key: need.get(s.course_code, 0.0) for s in sections},
        major={s.key for s in sections if kinds.get(s.course_code) in ("required", "major")},
        cut={
            s.key: _cut(history.cuts[s.key], grade, s.course_code in offered)
            for s in sections
            if s.key in history.cuts
        },
        major_share=needs.major_share(grade),
    )
    return fit, [s.key for s in near if s.course_code in fill]


def _most_common(values) -> int | None:
    found = Counter(v for v in values if v is not None).most_common(1)
    return found[0][0] if found else None


def _kind(course: _Course, mine: set[int]) -> str:
    """이수구분은 내 학과가 연 개설 목록의 것을 먼저 본다 (교차 개설이면 학과마다 다르다)."""
    ours = [area for unit, area in course.offerings if unit in mine]
    if any(a in REQUIRED_AREAS for a in ours):
        return "required"
    if any(a in MAJOR_AREAS for a in ours):
        return "major"
    if any(a in GENERAL_AREAS for _, a in course.offerings):
        return "general"
    return "other"


def _peer(counts: Counter, grade: int, major: bool) -> float:
    total = sum(counts.values())
    if not total:
        return 0.0
    mine = sum(n for (g, m), n in counts.items() if g == grade and (m or not major))
    return mine / total


def _cut(groups: dict, grade: int, major: bool) -> int:
    if (grade, major) in groups:
        return groups[(grade, major)]
    return max(groups.values(), default=0)


async def _history(db: AsyncSession, semester: int) -> _History:
    stamp = (
        semester,
        *(await db.execute(select(func.count(Bid.id), func.max(Bid.id)))).one(),
        await db.scalar(select(func.count(Course.id))),
    )
    if _cache["stamp"] != stamp:
        _cache.update(stamp=stamp, history=await _collect(db, semester))
    return _cache["history"]


async def _collect(db: AsyncSession, semester: int) -> _History:
    term = semester % 2
    terms: dict[int, set[int]] = defaultdict(set)
    for code, number in (
        await db.execute(
            select(Course.course_code_id, Course.semester)
            .distinct()
            .where(Course.closed.is_(False))
        )
    ).all():
        terms[code].add(number)

    grades: dict[int, set[int]] = defaultdict(set)
    offerings: dict[int, set[tuple[int, str]]] = defaultdict(set)
    levels: dict[int, int] = {}
    rows = await db.execute(
        select(Course.course_code_id, CourseCode.code, CourseTargetGrade.grade)
        .join(CourseCode, CourseCode.id == Course.course_code_id)
        .outerjoin(CourseTargetGrade, CourseTargetGrade.course_id == Course.id)
        .where(Course.semester == semester, Course.closed.is_(False))
    )
    for code, text, target in rows.all():
        digit = text[3:4]
        levels[code] = int(digit) if digit.isdigit() and 1 <= int(digit) <= 4 else 0
        if target is not None:
            grades[code].add(target)
    for code, unit, area in (
        await db.execute(
            select(Course.course_code_id, CourseOffering.offering_unit_id, Classification.name)
            .join(CourseOffering, CourseOffering.course_id == Course.id)
            .join(Classification, Classification.id == CourseOffering.classification_id)
            .where(Course.semester == semester, Course.closed.is_(False))
        )
    ).all():
        offerings[code].add((unit, area))
    courses = {
        code: _Course(
            frozenset(grades[code]),
            levels[code],
            tuple(sorted(offerings[code])),
            len(terms[code]) >= 2 and {s % 2 for s in terms[code]} == {term},
        )
        for code in levels
    }

    peers: dict[int, Counter] = defaultdict(Counter)
    for code, grade, major, n in (
        await db.execute(
            select(Course.course_code_id, Bid.grade, Bid.is_in_major, func.count(Bid.id))
            .join(Course, Course.id == Bid.course_id)
            .group_by(Course.course_code_id, Bid.grade, Bid.is_in_major)
        )
    ).all():
        peers[code][(grade, bool(major))] += n

    # 분반마다 시간표 학기 이전의 가장 최근 신청 기록. 학기 순서로 읽어 나중 학기가 덮어쓴다
    rejected = func.max(case((Bid.is_registered.is_(False), Bid.mileage), else_=0))
    latest: dict[Key, tuple[int, dict]] = {}
    for code, division, practice, number, grade, major, cut in (
        await db.execute(
            select(
                Course.course_code_id,
                Course.division,
                Course.practice_division,
                Course.semester,
                Bid.grade,
                Bid.is_in_major,
                rejected,
            )
            .join(Course, Course.id == Bid.course_id)
            .where(Course.semester <= semester)
            .group_by(
                Course.course_code_id,
                Course.division,
                Course.practice_division,
                Course.semester,
                Bid.grade,
                Bid.is_in_major,
            )
            .order_by(Course.semester)
        )
    ).all():
        key = (code, division, practice)
        if key not in latest or latest[key][0] != number:
            latest[key] = (number, {})
        latest[key][1][(grade, bool(major))] = cut or 0
    return _History(courses, peers, {k: groups for k, (_, groups) in latest.items()})
