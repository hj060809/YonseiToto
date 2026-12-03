"""저장한 1~4단계 입력을 시간표 엔진의 요청(TimetableRequest)으로 바꾼다.

    1단계 semester_statuses  → grade, isGraduate, creditCompletionRate, earnedBefPerAllowed
    내 정보 profiles          → budget, majorDepartments
    2단계 semester_courses    → required, wanted, excluded.courses, retakeCourses
    2단계 semester_areas      → groups (영역 → 그 영역의 후보 과목)
    2단계 max_credits         → maxCredits
    3단계 semester_preferences → excluded.times, preferredTimes, avoidTimes, freeDays,
                                keepMealTime, maxClassesPerDay, maxConsecutive
    4단계 semester_preferences → priorities, anchor, allocation

과목 번호는 course_codes.id, 학과 번호는 offering_departments.id 다 (engine 의 번호와 같다).
"""

import dataclasses
from dataclasses import dataclass, field
from enum import Enum

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from libs.auth.semester import ratio
from libs.catalog.graduation import find_graduation_credits
from libs.config import get_settings
from libs.db.models import (
    Classification,
    Course,
    CourseInfo,
    SemesterArea,
    SemesterCourse,
    SemesterPreference,
    SemesterStatus,
    User,
)
from libs.exceptions import BusinessException
from libs.plan import courses as plan
from libs.plan.engine import search as engine_search
from libs.plan.engine import timetable as tt
from libs.plan.priorities import DEFAULT_ALLOCATION, PRIORITIES

# 듣고 싶은 과목의 중요도. 꼭 듣는 과목은 엔진이 (가장 큰 중요도 + 1) 로 준다
WEIGHTS = {"wanted": 2.0, "optional": 1.0}
# 학점을 채울 때 쓰는 교양 이수구분과 그 과목 수 한도
FILL_AREAS = ("대교", "선교")
FILL_AREA_LIMIT = 40


@dataclass
class Built:
    request: "tt.TimetableRequest"
    # 엔진이 쓸 분반 목록
    sections: list["tt.Section"]
    # (학정 번호, 분반) → 과목 이름
    titles: dict[tuple[int, int], str] = field(default_factory=dict)
    # 분반 단위로 가공한 요청. 만족할 수 없는 요청이면 None
    resolved: "tt.ResolvedRequest | None" = None
    # 건물 번호 → 좌표, 앵커 → 좌표 (위치 점수용)
    building_points: dict = field(default_factory=dict)
    anchor_points: dict = field(default_factory=dict)
    # 가짜 강의 시간을 넣은 분반 (테스트용)
    fake_keys: set = field(default_factory=set)
    # 학점을 채울 때 넣어도 되는 분반 묶음들 (내 전공 → 교양 순서)
    fillers: list = field(default_factory=list)
    # 과목 번호 → 어디서 왔나: required, wanted, optional, area. 없으면 연픽이 채운 과목
    sources: dict[int, str] = field(default_factory=dict)
    # 요청을 만들 수는 있지만 시간표가 나오지 않을 이유 (학생에게 보여 줄 문장)
    problems: list[str] = field(default_factory=list)
    # 학생에게 보여 줄 요약
    summary: list[str] = field(default_factory=list)

    @property
    def has_times(self) -> bool:
        """분반에 강의 시간이 있는가. 없으면 시간표를 찾을 수 없다 (아직 데이터를 모으지 않음)."""
        return any(s.times for s in self.sections)


async def _area_candidates(
    db: AsyncSession, semester: int, area: str, mine: list[int]
) -> list[int]:
    statement = (
        select(CourseInfo.course_code_id)
        .distinct()
        .join(
            Course,
            (Course.course_code_id == CourseInfo.course_code_id)
            & (Course.division == CourseInfo.division),
        )
        .join(Classification, Classification.id == CourseInfo.classification_id)
        .where(Course.semester == semester, Classification.name == area)
    )
    if area in plan.MAJOR_AREAS:
        statement = statement.where(CourseInfo.offering_department_id.in_(mine))
    return sorted((await db.scalars(statement)).all())


async def _filler_courses(
    db: AsyncSession, user: User, semester: int, grade: int
) -> tuple[list[int], list[int]]:
    """학점을 채울 후보 과목 (내 전공의 내 학년까지 과목, 대학교양·선택교양 일부). 앞이 먼저."""
    major = [o.course_code_id for o in await plan.suggestions(db, user, grade)]
    general = (
        await db.scalars(
            select(CourseInfo.course_code_id)
            .distinct()
            .join(
                Course,
                (Course.course_code_id == CourseInfo.course_code_id)
                & (Course.division == CourseInfo.division),
            )
            .join(Classification, Classification.id == CourseInfo.classification_id)
            .where(Course.semester == semester, Classification.name.in_(FILL_AREAS))
            .order_by(CourseInfo.course_code_id)
            .limit(FILL_AREA_LIMIT)
        )
    ).all()
    return major, [c for c in general if c not in major]


async def _sections(
    db: AsyncSession, semester: int
) -> tuple[list["tt.Section"], dict[tuple[int, int], str]]:
    """(참고 학기의 개설 분반, 분반 → 과목 이름). 교수, 강의 시간, 건물은 아직 데이터가 없다."""
    rows = await db.execute(
        select(
            CourseInfo.title,
            Course.course_code_id,
            Course.division,
            CourseInfo.credits,
            CourseInfo.classification_id,
            CourseInfo.offering_department_id,
        )
        .join(
            CourseInfo,
            (CourseInfo.course_code_id == Course.course_code_id)
            & (CourseInfo.division == Course.division),
        )
        .where(Course.semester == semester)
    )
    rows = rows.all()
    sections = [
        tt.Section(
            course_code=r.course_code_id,
            division=r.division,
            credits=r.credits,
            professor=0,
            classification=r.classification_id,
            departure=r.offering_department_id,
            times=(),
        )
        for r in rows
    ]
    return sections, {(r.course_code_id, r.division): r.title for r in rows}


@dataclass
class Loaded:
    sections: list["tt.Section"]
    titles: dict[tuple[int, int], str]
    fake_keys: set
    building_points: dict
    anchor_points: dict


async def load_sections(db: AsyncSession, semester: int) -> Loaded:
    """참고 학기의 분반. 개발 환경에서는 비어 있는 강의 시간 등을 가짜로 채운다."""
    sections, titles = await _sections(db, semester)
    building_points: dict = {}
    anchor_points: dict = {}
    fake_keys: set = set()
    # FAKE: 테스트용 가짜 데이터 (engine/timetable/fake.py). 진짜 데이터가 모이면 이 블록을 지운다
    if get_settings().is_development:
        from timetable import fake

        sections, fake_keys = fake.fill_sections(sections)
        building_points, anchor_points = fake.BUILDING_POINTS, fake.ANCHOR_POINTS
    # FAKE 끝
    return Loaded(sections, titles, fake_keys, building_points, anchor_points)


async def build(db: AsyncSession, user: User) -> Built:
    number = plan.current_semester_number()
    status = await db.get(SemesterStatus, (user.id, number))
    if status is None or user.profile is None:
        raise BusinessException("이번 학기 정보를 먼저 저장해 주세요.", "NO_SEMESTER_STATUS")
    profile = user.profile
    semester = await plan.reference_semester(db)
    if semester is None:
        raise BusinessException("고를 수 있는 개설 과목이 없어요.", "NO_COURSE_LIST")

    choices = (
        await db.scalars(
            select(SemesterCourse)
            .where(SemesterCourse.user_id == user.id, SemesterCourse.semester == number)
            .order_by(SemesterCourse.sort)
        )
    ).all()
    areas = (
        await db.scalars(
            select(SemesterArea)
            .where(SemesterArea.user_id == user.id, SemesterArea.semester == number)
            .order_by(SemesterArea.sort)
        )
    ).all()
    pref = await db.get(SemesterPreference, (user.id, number))
    mine = await plan.my_offering_ids(db, user)
    graduation = await find_graduation_credits(db, profile.department_id, profile.admission_year)

    excluded_ids = [c.course_code_id for c in choices if c.level == "excluded"]
    groups = []
    problems = []
    for a in areas:
        label = plan.AREA_LABELS.get(a.area, a.area)
        candidates = [
            c for c in await _area_candidates(db, semester, a.area, mine) if c not in excluded_ids
        ]
        if len(candidates) < a.count:
            problems.append(
                f"{label}에서 {a.count}과목을 골랐는데, "
                f"들을 수 있는 과목이 {len(candidates)}개뿐이에요."
            )
        groups.append(
            tt.RequiredGroup(
                candidates=[tt.CourseRef(c) for c in candidates], count=a.count, label=label
            )
        )

    slots = (pref.time_slots if pref else None) or []

    def times(kind: str) -> list["tt.TimeSlot"]:
        return [tt.TimeSlot(s["day"], s["period"]) for s in slots if s["kind"] == kind]

    request = tt.TimetableRequest(
        grade=status.grade,
        budget=profile.mileage_budget,
        majorDepartments=mine,
        retakeCourses=[c.course_code_id for c in choices if c.is_retake and c.level != "excluded"],
        isGraduate=status.is_graduate,
        creditCompletionRate=ratio(status.earned_credits, graduation.credits),
        earnedBefPerAllowed=ratio(status.prev_earned_credits, status.prev_allowed_credits),
        constraints=tt.Constraints(
            required=[tt.CourseRef(c.course_code_id) for c in choices if c.level == "required"],
            excluded=tt.Exclusions(courses=excluded_ids, times=times("blocked")),
            groups=groups,
            maxCredits=status.max_credits or plan.DEFAULT_MAX_CREDITS,
        ),
        preferences=tt.Preferences(
            wanted=[
                tt.WantedCourse(tt.CourseRef(c.course_code_id), WEIGHTS[c.level])
                for c in choices
                if c.level in WEIGHTS
            ],
            preferredTimes=times("prefer"),
            avoidTimes=times("avoid"),
            freeDays=list(pref.free_days) if pref else [],
            keepMealTime=pref.keep_meal_time if pref else False,
            maxClassesPerDay=pref.max_classes_per_day if pref else None,
            maxConsecutive=pref.max_consecutive if pref else None,
            priorities=[
                tt.Priority(p) for p in ((pref.priorities if pref else None) or PRIORITIES)
            ],
            anchor=tt.Anchor(pref.anchor) if pref and pref.anchor else None,
            allocation=tt.AllocationStyle(
                (pref.allocation if pref else None) or DEFAULT_ALLOCATION
            ),
        ),
    )

    loaded = await load_sections(db, semester)
    sections, titles, fake_keys = loaded.sections, loaded.titles, loaded.fake_keys
    building_points, anchor_points = loaded.building_points, loaded.anchor_points

    # 학점 채우기 후보: 고른 과목, 안 들을 과목, 수업 안 되는 시간에 걸리는 분반은 뺀다
    chosen_ids = {ch.course_code_id for ch in choices}
    blocked = set(request.constraints.excluded.times)
    fillers = []
    for tier in await _filler_courses(db, user, semester, status.grade):
        ids = set(tier) - chosen_ids
        fillers.append(
            [x.key for x in sections if x.course_code in ids and not blocked.intersection(x.times)]
        )
    sources = {ch.course_code_id: ch.level for ch in choices if ch.level != "excluded"}
    for g in groups:
        for ref in g.candidates:
            sources.setdefault(ref.course_code, "area")
    c = request.constraints
    if not c.required and not c.groups and not request.preferences.wanted:
        problems.append("고른 과목이나 영역이 없어요. 2단계에서 과목을 담아 주세요.")
    # 엔진의 가공 단계(resolve)를 돌려 만족할 수 없는 요청을 미리 찾는다
    # 앵커 좌표가 없으면 앵커를 빼고 가공한다 (위치 점수에서 앵커만 빠진다)
    check = request
    if request.preferences.anchor is not None and request.preferences.anchor not in anchor_points:
        check = dataclasses.replace(
            request, preferences=dataclasses.replace(request.preferences, anchor=None)
        )
    resolved = None
    try:
        resolved = tt.resolve(check, sections, anchor_points)
    except ValueError:
        if not problems:
            problems.append(
                "조건을 모두 지키는 과목 조합이 없어요. 안 들을 과목이나 영역을 줄여 주세요."
            )

    summary = [
        f"꼭 듣는 과목 {len(c.required)}개, 듣고 싶은 과목 {len(request.preferences.wanted)}개",
        f"영역 {len(groups)}개에서 {sum(g.count for g in groups)}과목",
        f"최대 {c.maxCredits}학점, 마일리지 {request.budget}",
    ]
    return Built(
        request=request,
        sections=sections,
        problems=problems,
        summary=summary,
        titles=titles,
        resolved=resolved,
        building_points=building_points,
        anchor_points=anchor_points,
        fake_keys=fake_keys,
        fillers=fillers,
        sources=sources,
    )


def search(built: Built, top_k: int = 5) -> "engine_search.SearchResult":
    """가공한 요청으로 시간표 후보를 찾는다. 요청에 문제가 있으면 빈 결과."""
    if built.resolved is None or built.problems or not built.has_times:
        return engine_search.SearchResult([], None)
    return engine_search.search(
        built.resolved,
        built.sections,
        budget=built.request.budget,
        building_points=built.building_points,
        fillers=built.fillers,
        fill_to=built.request.constraints.maxCredits,
        top_k=top_k,
    )


def to_json(value):
    """엔진 요청을 JSON 으로 (화면 확인과 저장용). Enum 은 값으로, dataclass 는 dict 로."""
    if dataclasses.is_dataclass(value):
        return {f.name: to_json(getattr(value, f.name)) for f in dataclasses.fields(value)}
    if isinstance(value, Enum):
        return value.value
    if isinstance(value, (list, tuple, set)):
        return [to_json(v) for v in value]
    return value
