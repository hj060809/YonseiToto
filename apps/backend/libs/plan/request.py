"""저장한 1~4단계 입력을 시간표 엔진의 요청(TimetableRequest)으로 바꾼다.

    1단계 semester_statuses  → grade, isGraduate, creditCompletionRate, earnedBefPerAllowed
    내 정보 profiles          → budget, majorDepartments
    2단계 semester_courses    → required, wanted, excluded.courses, retakeCourses
    2단계 semester_areas      → groups (영역 → 그 영역의 후보 과목)
    2단계 max_credits         → maxCredits
    3단계 semester_preferences → excluded.times, preferredTimes, avoidTimes, freeDays,
                                keepMealTime, maxClassesPerDay, maxConsecutive
    4단계 semester_preferences → priorities, anchor, allocation

과목 번호는 courses.id, 학과 번호는 offering_units.id 다 (engine 의 번호와 같다).
"""

import dataclasses
import math
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from enum import Enum

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from libs.auth.semester import ratio
from libs.catalog.graduation import find_graduation_credits
from libs.db.models import Anchor as AnchorPlace
from libs.db.models import (
    Building,
    Classification,
    Classroom,
    Course,
    CourseCode,
    CourseOffering,
    CourseProfessor,
    CourseTime,
    Professor,
    SemesterArea,
    SemesterCourse,
    SemesterPreference,
    SemesterStatus,
    User,
)
from libs.exceptions import BusinessException
from libs.plan import courses as plan
from libs.plan import popularity
from libs.plan.engine import search as engine_search
from libs.plan.engine import timetable as tt
from libs.plan.priorities import DEFAULT_ALLOCATION, PRIORITIES

# 듣고 싶은 과목의 중요도. 꼭 듣는 과목은 엔진이 (가장 큰 중요도 + 1) 로 준다
WEIGHTS = {"wanted": 2.0, "optional": 1.0}
# 학점을 채울 때 쓰는 교양 이수구분과 그 과목 수 한도
FILL_AREAS = ("대교", "선교")
FILL_AREA_LIMIT = 40


@dataclass
class Detail:
    """화면에 보여 줄 분반 정보 (엔진은 쓰지 않는다)."""

    code: str  # 학정 번호 (예: MAT2103)
    practice_division: int  # 실습 분반 (없으면 0)
    professors: list[str]  # 교수 이름 (없으면 빈 목록 = 미정)
    rooms: list[str]  # 강의실 이름 (수업 시간 순서, 겹치지 않게. 강의실 미정은 뺀다)


@dataclass
class Built:
    request: "tt.TimetableRequest"
    # 엔진이 쓸 분반 목록
    sections: list["tt.Section"]
    # (학정 번호, 분반, 실습 분반) → 과목 이름
    titles: dict[tuple[int, int, int], str] = field(default_factory=dict)
    # (학정 번호, 분반, 실습 분반) → 화면에 보여 줄 분반 정보
    details: dict[tuple[int, int, int], Detail] = field(default_factory=dict)
    # 분반 단위로 가공한 요청. 만족할 수 없는 요청이면 None
    resolved: "tt.ResolvedRequest | None" = None
    # 건물 번호 → 좌표, 앵커 → 좌표 (위치 점수용)
    building_points: dict = field(default_factory=dict)
    anchor_points: dict = field(default_factory=dict)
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
        """분반에 강의 시간이 있는가. 없으면 시간표를 찾을 수 없다."""
        return any(s.times or s.overlap_times for s in self.sections)


async def _area_candidates(
    db: AsyncSession, semester: int, area: str, mine: list[int]
) -> list[int]:
    # 이수구분과 개설 학과는 같은 개설 목록 줄에서 본다 (교차 개설이면 학과마다 이수구분이 다르다)
    statement = (
        select(Course.course_code_id)
        .distinct()
        .join(CourseOffering, CourseOffering.course_id == Course.id)
        .join(Classification, Classification.id == CourseOffering.classification_id)
        .where(
            Course.semester == semester,
            Course.closed.is_(False),
            Classification.name == area,
        )
    )
    if area in plan.MAJOR_AREAS:
        statement = statement.where(CourseOffering.offering_unit_id.in_(mine))
    return sorted((await db.scalars(statement)).all())


async def _filler_courses(
    db: AsyncSession, user: User, semester: int, grade: int
) -> tuple[list[int], list[int]]:
    """학점을 채울 후보 과목 (내 전공의 내 학년까지 과목, 대학교양·선택교양 일부). 앞이 먼저."""
    major = [o.course_code_id for o in await plan.suggestions(db, user, grade)]
    general = (
        await db.scalars(
            select(Course.course_code_id)
            .distinct()
            .join(CourseOffering, CourseOffering.course_id == Course.id)
            .join(Classification, Classification.id == CourseOffering.classification_id)
            .where(
                Course.semester == semester,
                Course.closed.is_(False),
                Classification.name.in_(FILL_AREAS),
            )
            .order_by(Course.course_code_id)
            .limit(FILL_AREA_LIMIT)
        )
    ).all()
    return major, [c for c in general if c not in major]


# 위치 점수용 앵커 → 기준 위치 (anchors 표의 신촌 캠퍼스 이름). 앞은 정문, 뒤는 후문(북문)
ANCHOR_NAMES = {"front": "정문", "back": "북문"}
ANCHOR_CAMPUS = "신촌"
# 엔진은 좌표를 0~10 격자로 본다. 기준 캠퍼스의 문들이 이 안에 들어가게 줄인다
GRID = 10.0
METERS_PER_DEGREE = 111_320.0


@dataclass
class Loaded:
    sections: list["tt.Section"]
    titles: dict[tuple[int, int, int], str]
    # 건물 번호 (엔진용 정수) → 좌표, 앵커 → 좌표
    building_points: dict
    anchor_points: dict
    # 건물 번호 (엔진용 정수) → 건물 이름
    building_names: dict[int, str] = field(default_factory=dict)
    # (학정 번호, 분반, 실습 분반) → 화면에 보여 줄 분반 정보
    details: dict[tuple[int, int, int], Detail] = field(default_factory=dict)


def _grid(
    buildings: list, anchors: list
) -> tuple[dict[str, tuple[float, float]], dict[tuple[str, str], tuple[float, float]]]:
    """위도·경도를 미터로 바꾸고, 기준 캠퍼스의 문(기준 위치)들이 0~10 격자에 들어가게 줄인다.
    건물 좌표는 캠퍼스가 잘못 적힌 것이 있어서 (예: 국제캠퍼스 자리의 신촌 건물) 틀로 쓰지 않는다.
    문 밖 건물은 격자를 조금 벗어나고, 다른 캠퍼스는 같은 비율로 멀리 놓인다
    (위치 점수가 0 이 된다)."""
    base = [(a.latitude, a.longitude) for a in anchors if a.campus == ANCHOR_CAMPUS] or [
        (b.latitude, b.longitude) for b in buildings
    ]
    if not base:
        return {}, {}
    lat0 = min(p[0] for p in base)
    lon0 = min(p[1] for p in base)
    cos = math.cos(math.radians(lat0))

    def meters(lat: float, lon: float) -> tuple[float, float]:
        return (lon - lon0) * METERS_PER_DEGREE * cos, (lat - lat0) * METERS_PER_DEGREE

    extent = max(max(meters(*p)) for p in base) or 1.0

    def point(lat: float, lon: float) -> tuple[float, float]:
        x, y = meters(lat, lon)
        return x / extent * GRID, y / extent * GRID

    return (
        {b.id: point(b.latitude, b.longitude) for b in buildings},
        {(a.campus, a.name): point(a.latitude, a.longitude) for a in anchors},
    )


async def load_sections(db: AsyncSession, semester: int) -> Loaded:
    """참고 학기의 분반 (교수, 수업 시간, 강의 건물, 캠퍼스) 과 위치 점수용 좌표.

    건물은 그 분반 수업 시간들의 강의실 건물 중 가장 많이 쓰는 것이다.
    겹쳐도 되는 강의실 (classrooms.allows_overlap, 동영상콘텐츠 등) 의 칸은
    overlap_times 로 따로 둔다.
    교수가 없으면 0 (여러 명이면 번호가 가장 작은 교수).
    학생 선호도 (rating) 는 그 분반 교수들의 선호도 평균이다 (libs/plan/popularity.py).
    강의실이 없으면 건물·캠퍼스를 None 으로 둔다 (엔진이 모르는 값으로 다룬다).
    """
    rows = (
        await db.execute(
            select(
                Course.id,
                Course.title,
                Course.course_code_id,
                Course.division,
                Course.practice_division,
                Course.credits,
                CourseCode.code,
            )
            .join(CourseCode, CourseCode.id == Course.course_code_id)
            # 폐강 분반은 시간표 후보로 쓰지 않는다
            .where(Course.semester == semester, Course.closed.is_(False))
        )
    ).all()
    times = (
        await db.execute(
            select(
                CourseTime.course_id,
                CourseTime.day,
                CourseTime.period,
                Classroom.building_id,
                Classroom.allows_overlap,
                Classroom.name.label("room"),
            )
            .join(Course, Course.id == CourseTime.course_id)
            .outerjoin(Classroom, Classroom.id == CourseTime.classroom_id)
            .where(Course.semester == semester)
            .order_by(CourseTime.course_id, CourseTime.day, CourseTime.period)
        )
    ).all()
    buildings = (await db.scalars(select(Building).order_by(Building.id))).all()
    anchors = (await db.scalars(select(AnchorPlace))).all()
    # 개설 목록 (교차 개설이면 여럿). 대표 (sort 0) 가 먼저
    offerings: dict[int, list] = defaultdict(list)
    for o in (
        await db.execute(
            select(
                CourseOffering.course_id,
                CourseOffering.offering_unit_id,
                CourseOffering.classification_id,
            )
            .join(Course, Course.id == CourseOffering.course_id)
            .where(Course.semester == semester)
            .order_by(CourseOffering.course_id, CourseOffering.sort)
        )
    ).all():
        offerings[o.course_id].append(o)
    teachers: dict[int, list[int]] = defaultdict(list)
    names: dict[int, list[str]] = defaultdict(list)
    for course_id, professor_id, name in (
        await db.execute(
            select(CourseProfessor.course_id, CourseProfessor.professor_id, Professor.name)
            .join(Course, Course.id == CourseProfessor.course_id)
            .join(Professor, Professor.id == CourseProfessor.professor_id)
            .where(Course.semester == semester)
            .order_by(CourseProfessor.course_id, CourseProfessor.professor_id)
        )
    ).all():
        teachers[course_id].append(professor_id)
        names[course_id].append(name)
    # 엔진은 분반마다 교수 한 명을 본다. 여러 교수가 함께 가르치면 번호가 가장 작은 교수
    professor = {course_id: min(ids) for course_id, ids in teachers.items()}
    liked = await popularity.professor_scores(db)

    slots: dict[int, list] = defaultdict(list)
    overlap: dict[int, list] = defaultdict(list)  # 겹쳐도 되는 칸 (동영상콘텐츠 등)
    used: dict[int, Counter] = defaultdict(Counter)
    rooms: dict[int, list[str]] = defaultdict(list)
    for t in times:
        if t.room and t.room not in rooms[t.course_id]:
            rooms[t.course_id].append(t.room)
        (overlap if t.allows_overlap else slots)[t.course_id].append(tt.TimeSlot(t.day, t.period))
        if t.building_id:
            used[t.course_id][t.building_id] += 1

    number = {b.id: i for i, b in enumerate(buildings, start=1)}
    campus_number = {c: i for i, c in enumerate(sorted({b.campus for b in buildings}), start=1)}
    campus_of = {b.id: campus_number[b.campus] for b in buildings}

    sections = []
    for r in rows:
        building = used[r.id].most_common(1)[0][0] if used[r.id] else None
        sections.append(
            tt.Section(
                course_code=r.course_code_id,
                division=r.division,
                practice_division=r.practice_division,
                credits=r.credits,
                professor=professor.get(r.id, 0),
                classifications=tuple(o.classification_id for o in offerings[r.id]),
                departures=tuple(o.offering_unit_id for o in offerings[r.id]),
                times=tuple(slots[r.id]),
                overlap_times=tuple(overlap[r.id]),
                building=number.get(building),
                campus=campus_of.get(building),
                rating=popularity.section_score(liked, teachers.get(r.id, [])),
            )
        )

    points, anchor_xy = _grid(buildings, anchors)
    anchor_points = {
        tt.Anchor(key): anchor_xy[(ANCHOR_CAMPUS, name)]
        for key, name in ANCHOR_NAMES.items()
        if (ANCHOR_CAMPUS, name) in anchor_xy
    }
    return Loaded(
        sections=sections,
        titles={(r.course_code_id, r.division, r.practice_division): r.title for r in rows},
        building_points={number[k]: v for k, v in points.items()},
        anchor_points=anchor_points,
        building_names={number[b.id]: b.name for b in buildings},
        details={
            (r.course_code_id, r.division, r.practice_division): Detail(
                r.code, r.practice_division, names.get(r.id, []), rooms.get(r.id, [])
            )
            for r in rows
        },
    )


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
    sections, titles = loaded.sections, loaded.titles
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
        details=loaded.details,
        resolved=resolved,
        building_points=building_points,
        anchor_points=anchor_points,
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
