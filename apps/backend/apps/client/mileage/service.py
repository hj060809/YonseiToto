"""6단계: 확정한 시간표의 과목에 마일리지를 나눈다 (bet 의 SOTA 모델).

    warm       서버를 켤 때 모델과 과거 기록을 미리 불러 둔다 (처음 요청이 오래 걸리지 않게)
    plan       과목별 추천 마일리지, 합격 확률, 합격 확률 곡선 (1~36점)
    save       학생이 고친 마일리지를 그 시간표(semester_timetables.sections 의 "mileage")에 저장
    history    한 분반의 지난 학기 공식 마일리지 결과 (정원, 상한, 신청 기록 전부)
    admission_chances  시간표 후보마다 bet 합격 확률 (시간표 엔진이 상위 후보를 다시 매길 때 쓴다)

모델·과거 기록은 한 번만 불러 모든 요청이 같은 객체를 쓴다 (bet/SERVICE_INPUT.md).
모델 계산은 잠금 하나로 차례로 처리한다.

분반마다 공식 정원·마일리지 상한이 있는 가장 최근 학기의 개설 정보로 계산한다.
그런 학기가 하나도 없는 분반은 자동 배분에서 빼고 (0점) 학생이 직접 점수를 넣는다.
    no_record  전에 열린 적 있는 분반인데 공식 마일리지 기록이 없다
    new        시간표 분반을 가져온 학기 (plan.reference_semester) 전에는 열린 적 없는 분반이다
"""

import asyncio
import logging
import math
import threading
from dataclasses import dataclass

import bet
import numpy as np
from bet.dataset import STANDARD_COMPLETION_RATE, STANDARD_EARNED_RATE, Choice, Student
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from timetable.input import AllocationStyle, TimetableRequest

from apps.client.catalog.graduation import find_graduation_credits
from apps.client.planning import courses as plan
from apps.client.semester.service import ratio
from apps.client.timetable import draft as drafts
from libs import bet_data
from libs.database.models.account import User
from libs.database.models.catalog import Course, CourseProfessor, Professor
from libs.database.models.mileage import Bid
from libs.database.models.planning import SemesterCourse, SemesterPreference
from libs.database.models.semester import SemesterStatus
from libs.graphql import BusinessException

log = logging.getLogger(__name__)

MAX_PER_COURSE = 36
# 과목 출처 → 중요도. 4단계에서 "골고루 붙기"를 고르면 제곱근으로 차이를 줄인다
WEIGHTS = {
    "required": 4.0,
    "wanted": 2.0,
    "area": 1.5,
    "manual": 1.5,
    "optional": 1.0,
    "filler": 1.0,
}
# bet 은 신청 과목 수 6 초과를 6 과 같게 친다 (bet.dataset.Student.requested)
REQUESTED_LIMIT = 6
# 공식 기록이 없는 분반의 합격 가능성 (시간표 엔진이 커트라인을 모를 때와 같다)
UNKNOWN_CHANCE = 0.5


@dataclass
class _Loaded:
    model: object  # bet.Distributor
    history: list
    # (학정 번호, 분반) → bet Course. 분반마다 정원·상한이 있는 가장 최근 학기의 개설 정보
    upcoming: dict
    # (학정 번호, 분반) → upcoming 의 개설 정보를 가져온 학기 번호
    based_on: dict
    # (학정 번호, 분반) → 그 분반이 DB 에 처음 나온 학기 번호 (정원이 없어도 센다)
    first_seen: dict


_lock = threading.Lock()
_loaded: _Loaded | None = None


def _load() -> _Loaded:
    global _loaded
    with _lock:
        if _loaded is None:
            history = bet_data.load()
            model = bet.sota_model()
            reference = _reference()
            upcoming, based_on = {}, {}
            for dataset in history:  # 학기 순서라 나중 학기가 덮어쓴다
                # 시간표 분반을 가져온 학기 (plan.reference_statement) 뒤의 개설 정보는 쓰지 않는다
                if reference is not None and dataset.semester > reference:
                    continue
                for c in dataset.courses:
                    upcoming[(c.course_code, c.division)] = c
                    based_on[(c.course_code, c.division)] = dataset.semester
            _loaded = _Loaded(model, history, upcoming, based_on, _first_seen())
            log.info("bet 모델을 불러왔다: %s, 과거 %d학기", model.name, len(history))
        return _loaded


def _reference() -> int | None:
    from libs.database import make_sync_engine

    with make_sync_engine().connect() as conn:
        return conn.execute(plan.reference_statement()).scalar()


def _first_seen() -> dict[tuple[int, int], int]:
    from libs.database import make_sync_engine

    statement = select(Course.course_code_id, Course.division, func.min(Course.semester)).group_by(
        Course.course_code_id, Course.division
    )
    with make_sync_engine().connect() as conn:
        return {(c, d): s for c, d, s in conn.execute(statement)}


def semester_text(number: int) -> str:
    """학기 번호 → "2025-1"."""
    return f"{(number + 1) // 2}-{1 if number % 2 else 2}"


def warm() -> None:
    """뒤에서 미리 불러 둔다. 실패해도 서버는 켠다 (요청할 때 다시 시도)."""

    def run():
        try:
            _load()
        except Exception:
            log.exception("bet 모델을 미리 불러오지 못했다")

    threading.Thread(target=run, name="bet-warm", daemon=True).start()


@dataclass
class Row:
    course_code_id: int
    division: int
    practice_division: int
    title: str
    credits: float
    source: str
    times: list
    # 다른 수업과 겹쳐도 되는 칸 (동영상콘텐츠 등)
    overlap_times: list
    cap: int
    weight: float
    is_in_major: bool
    is_first: bool
    recommended: int
    # 공식 기록이 없는 분반은 빈 목록
    curve: list[float]
    # 저장한 마일리지. 저장한 적이 없으면 None
    saved: int | None
    # predicted (예측함) | no_record (공식 마일리지 기록 없음) | new (새로 개설된 과목)
    record: str
    # 예측에 쓴 개설 정보의 학기 ("2025-1"). 예측하지 않았으면 None
    based_on: str | None


@dataclass
class Plan:
    budget: int
    # 이번 학기 ("2026-2")
    semester: str
    rows: list[Row]
    # 동점 조건 중 모르는 값을 기준 학생 값으로 채웠는가
    standard_used: list[str]


def _compute(student, keys: list[tuple[int, int]]):
    """(곡선, 추천 마일리지, 과목 상한)."""
    loaded = _load()
    caps = [int(loaded.upcoming[k].maxMileage) for k in keys]
    with _lock:
        curves, bids = loaded.model.plan(student, list(loaded.upcoming.values()), loaded.history)
    return curves, bids, caps


def admission_chances(
    request: TimetableRequest, sources: dict[int, str], candidates: list[list[tuple[int, int, int]]]
) -> list[float]:
    """시간표 후보마다 합격 확률의 평균. 동기 함수라 스레드에서 부른다.

    후보마다 6단계처럼 마일리지를 나눠 걸고, 건 점수에서의 합격 확률을 본다 (0점이면 0).
    공식 기록이 없는 분반은 UNKNOWN_CHANCE. 곡선은 분반마다 따로 나오고 학생 값 중 신청 과목 수만
    후보마다 달라서, 신청 과목 수가 같은 후보끼리 모아 한 번에 예측한다.
    """
    if not request.budget:
        return [UNKNOWN_CHANCE] * len(candidates)
    loaded = _load()
    majors, retakes = set(request.majorDepartments), set(request.retakeCourses)
    balanced = request.preferences.allocation is AllocationStyle.BALANCED
    known = [[k[:2] for k in keys if k[:2] in loaded.upcoming] for keys in candidates]

    def choice(key: tuple[int, int]) -> Choice:
        w = WEIGHTS.get(sources.get(key[0], "filler"), 1.0)
        in_major = bool(set(loaded.upcoming[key].departures) & majors)
        weight = math.sqrt(w) if balanced else w
        return Choice(key[0], key[1], in_major, weight, key[0] not in retakes)

    def student(choices: list[Choice], requested: int) -> Student:
        return Student(
            grade=request.grade,
            budget=request.budget,
            choices=choices,
            requested=requested,
            isGraduate=bool(request.isGraduate),
            creditCompletionRate=request.creditCompletionRate or STANDARD_COMPLETION_RATE,
            earnedBefPerAllowed=request.earnedBefPerAllowed or STANDARD_EARNED_RATE,
        )

    upcoming = list(loaded.upcoming.values())
    curves = {}  # (신청 과목 수, (학정 번호, 분반)) → 곡선 (36,)
    chances = []
    with _lock:
        for n in {min(len(k), REQUESTED_LIMIT) for k in known if k}:
            keys = sorted({key for k in known if min(len(k), REQUESTED_LIMIT) == n for key in k})
            choices = [choice(k) for k in keys]
            predicted = loaded.model.curves(student(choices, n), upcoming, loaded.history)
            curves.update({(n, k): c for k, c in zip(keys, predicted, strict=True)})
        for keys, found in zip(candidates, known, strict=True):
            if not found:
                chances.append(UNKNOWN_CHANCE)
                continue
            n = min(len(found), REQUESTED_LIMIT)
            rows = np.array([curves[(n, k)] for k in found])
            weights = [choice(k).weight for k in found]
            caps = [int(loaded.upcoming[k].maxMileage) for k in found]
            bids = loaded.model.allocator.allocate(rows, weights, caps, request.budget)
            won = sum(float(r[b - 1]) for r, b in zip(rows, bids, strict=True) if b > 0)
            chances.append((won + UNKNOWN_CHANCE * (len(keys) - len(found))) / len(keys))
    return chances


async def _student_parts(db: AsyncSession, user: User):
    number = plan.current_semester_number()
    status = await db.get(SemesterStatus, (user.id, number))
    if status is None or user.profile is None:
        raise BusinessException("이번 학기 정보를 먼저 저장해 주세요.", "NO_SEMESTER_STATUS")
    pref = await db.get(SemesterPreference, (user.id, number))
    retakes = set(
        (
            await db.scalars(
                select(SemesterCourse.course_code_id).where(
                    SemesterCourse.user_id == user.id,
                    SemesterCourse.semester == number,
                    SemesterCourse.is_retake.is_(True),
                )
            )
        ).all()
    )
    profile = user.profile
    graduation = await find_graduation_credits(db, profile.department_id, profile.admission_year)
    mine = set(await plan.my_offering_ids(db, user))
    return status, pref, retakes, mine, ratio(status.earned_credits, graduation.credits)


async def plan_for(db: AsyncSession, user: User, timetable_id: int) -> Plan:
    row = await drafts.get(db, user, timetable_id)
    if not row.confirmed:
        raise BusinessException("먼저 시간표를 확정해 주세요.", "NO_CONFIRMED_TIMETABLE")
    entries = drafts.entries_of(row)
    saved = {drafts.key_of(e): e.get("mileage") for e in row.sections}
    shown = await drafts.details(db, entries)
    status, pref, retakes, mine, completion = await _student_parts(db, user)
    loaded = await asyncio.to_thread(_load)

    # bet 은 분반을 (학정 번호, 분반) 으로 본다.
    # 실습 분반이 여럿이면 번호가 가장 작은 것의 기록이다 (libs/bet_data)
    present = [s for s in shown if s.section.key[:2] in loaded.upcoming]

    balanced = bool(pref and pref.allocation == "balanced")

    def weight_of(s) -> float:
        w = WEIGHTS.get(s.entry.source, 1.0)
        return math.sqrt(w) if balanced else w

    weights = [weight_of(s) for s in present]
    # 이 과목을 연 학과 중 하나라도 내 학과면 전공자 (교차 개설)
    in_major = [bool(set(loaded.upcoming[s.section.key[:2]].departures) & mine) for s in present]
    first = [s.section.course_code not in retakes for s in present]
    choices = [
        Choice(s.section.course_code, s.section.division, m, w, f)
        for s, m, w, f in zip(present, in_major, weights, first, strict=True)
    ]
    earned = ratio(status.prev_earned_credits, status.prev_allowed_credits)
    standard_used = []
    if completion is None:
        standard_used.append("총 이수 비율")
    if earned is None:
        standard_used.append("직전 학기 이수 비율")
    budget = user.profile.mileage_budget
    student = Student(
        grade=user.profile.grade,
        budget=budget,
        choices=choices,
        requested=len(choices),
        isGraduate=bool(user.profile.is_graduate),
        creditCompletionRate=completion if completion is not None else STANDARD_COMPLETION_RATE,
        earnedBefPerAllowed=earned if earned is not None else STANDARD_EARNED_RATE,
    )
    keys = [s.section.key[:2] for s in present]
    curves, bids, caps = (
        await asyncio.to_thread(_compute, student, keys) if present else ([], [], [])
    )
    index = {s.section.key: i for i, s in enumerate(present)}
    number = plan.current_semester_number()
    reference = await plan.reference_semester(db)

    def row_of(s) -> Row:
        i = index.get(s.section.key)
        common = dict(
            course_code_id=s.section.course_code,
            division=s.section.division,
            practice_division=s.section.practice_division,
            title=s.title,
            credits=s.section.credits,
            source=s.entry.source,
            times=list(s.section.times),
            overlap_times=list(s.section.overlap_times),
            saved=saved.get(s.section.key),
        )
        if i is not None:
            return Row(
                **common,
                cap=caps[i],
                weight=weights[i],
                is_in_major=in_major[i],
                is_first=first[i],
                recommended=int(bids[i]),
                curve=[round(float(p), 4) for p in curves[i]],
                record="predicted",
                based_on=semester_text(loaded.based_on[s.section.key[:2]]),
            )
        seen = loaded.first_seen.get(s.section.key[:2])
        return Row(
            **common,
            cap=MAX_PER_COURSE,
            weight=weight_of(s),
            is_in_major=False,
            is_first=s.section.course_code not in retakes,
            recommended=0,
            curve=[],
            record="no_record" if seen is not None and reference and seen < reference else "new",
            based_on=None,
        )

    return Plan(
        budget=budget,
        semester=semester_text(number),
        rows=[row_of(s) for s in shown],
        standard_used=standard_used,
    )


async def save(
    db: AsyncSession, user: User, timetable_id: int, bids: dict[tuple[int, int, int], int]
) -> None:
    row = await drafts.get(db, user, timetable_id)
    if not row.confirmed:
        raise BusinessException("먼저 시간표를 확정해 주세요.", "NO_CONFIRMED_TIMETABLE")
    keys = {drafts.key_of(e) for e in row.sections}
    if not set(bids) <= keys:
        raise BusinessException("시간표에 없는 과목이 있어요.", "UNKNOWN_SECTION")
    loaded = await asyncio.to_thread(_load)
    budget = user.profile.mileage_budget if user.profile else 0
    for key, m in bids.items():
        course = loaded.upcoming.get(key[:2])
        cap = int(course.maxMileage) if course else MAX_PER_COURSE
        if not 0 <= m <= cap:
            raise BusinessException(f"한 과목에 0~{cap}점을 걸 수 있어요.", "INVALID_MILEAGE")
    if sum(bids.values()) > budget:
        raise BusinessException(f"마일리지는 모두 합쳐 {budget}점까지예요.", "OVER_BUDGET")
    if sum(1 for m in bids.values() if m >= MAX_PER_COURSE) > 1:
        raise BusinessException(
            f"{MAX_PER_COURSE}점은 한 과목에만 걸 수 있어요.", "TOO_MANY_MAX_BIDS"
        )
    row.sections = [
        {**e, "mileage": bids[drafts.key_of(e)]} if drafts.key_of(e) in bids else e
        for e in row.sections
    ]
    await db.flush()


@dataclass
class BidRecord:
    mileage: int
    grade: int
    is_in_major: bool
    # 그 학생이 신청한 과목 수
    requested: int
    is_graduate: bool
    is_first: bool
    # 합격 (수강 확정)
    is_registered: bool
    # 총 이수 학점 / 졸업 학점
    credit_completion_rate: float
    # 직전 학기 이수 학점 / 수강 가능 학점
    earned_bef_per_allowed: float


@dataclass
class Record:
    semester: str
    # 실습 분반 (없으면 0)
    practice_division: int
    professors: list[str]
    capacity: int
    max_mileage: int
    major_quota: int | None
    # 신청 기록 전부. 마일리지 높은 순, 같으면 합격이 먼저
    bids: list[BidRecord]


async def history(db: AsyncSession, course_code_id: int, division: int) -> list[Record]:
    """이 분반 (학정 번호, 분반) 의 공식 마일리지 결과. 정원이 있는 학기만, 최근 학기부터."""
    courses = (
        await db.execute(
            select(
                Course.id,
                Course.semester,
                Course.practice_division,
                Course.capacity,
                Course.max_mileage,
                Course.major_quota,
            )
            .where(
                Course.course_code_id == course_code_id,
                Course.division == division,
                Course.capacity.is_not(None),
                Course.max_mileage.is_not(None),
            )
            .order_by(Course.semester.desc(), Course.practice_division)
        )
    ).all()
    ids = [c.id for c in courses]
    names: dict[int, list[str]] = {}
    bids: dict[int, list[BidRecord]] = {}
    if ids:
        for course_id, name in await db.execute(
            select(CourseProfessor.course_id, Professor.name)
            .join(Professor, Professor.id == CourseProfessor.professor_id)
            .where(CourseProfessor.course_id.in_(ids))
            .order_by(Professor.name)
        ):
            names.setdefault(course_id, []).append(name)
        for b in await db.scalars(
            select(Bid)
            .where(Bid.course_id.in_(ids))
            .order_by(Bid.mileage.desc(), Bid.is_registered.desc(), Bid.id)
        ):
            bids.setdefault(b.course_id, []).append(
                BidRecord(
                    mileage=b.mileage,
                    grade=b.grade,
                    is_in_major=b.is_in_major,
                    requested=b.requested,
                    is_graduate=b.is_graduate,
                    is_first=b.is_first,
                    is_registered=b.is_registered,
                    credit_completion_rate=b.credit_completion_rate,
                    earned_bef_per_allowed=b.earned_bef_per_allowed,
                )
            )
    return [
        Record(
            semester=semester_text(c.semester),
            practice_division=c.practice_division,
            professors=names.get(c.id, []),
            capacity=c.capacity,
            max_mileage=c.max_mileage,
            major_quota=c.major_quota,
            bids=bids.get(c.id, []),
        )
        for c in courses
    ]
