from datetime import datetime
from typing import cast

import strawberry
from sqlalchemy import select
from sqlalchemy.orm import selectinload
from starlette.requests import Request
from starlette.responses import Response
from strawberry.extensions import MaskErrors
from strawberry.scalars import JSON
from strawberry.types import Info

from libs.auth import rate_limit
from libs.auth.account import (
    ProfileInput,
    SignUp,
    delete_account,
    log_in,
    request_code,
    sign_up,
    update_profile,
)
from libs.auth.semester import (
    StatusInput,
    ratio,
    save_status,
    semester_number,
    target_semester,
)
from libs.auth.session import current_user, end_session, start_session
from libs.catalog.budget import find_budget
from libs.catalog.graduation import find_graduation_credits
from libs.db.models import (
    College,
    Department,
    OfferingUnit,
    Profile,
    SemesterStatus,
    User,
)
from libs.exceptions import BusinessException
from libs.graphql import Context
from libs.plan import courses as plan
from libs.plan import draft as drafts
from libs.plan import mileage as mileages
from libs.plan import priorities as ranking
from libs.plan import request as engine_request
from libs.plan import times


@strawberry.type(name="Department")
class DepartmentType:
    id: str
    name: str
    college_id: str
    # 엔진 요청 majorDepartments 에 넣는 번호. 과목 데이터와 아직 못 이은 학과는 null
    engine_department_id: int | None


@strawberry.type(name="College")
class CollegeType:
    id: str
    name: str
    departments: list[DepartmentType]


@strawberry.type
class MileageBudget:
    # 한 학기 마일리지 총량. 수강편람 표에 기준이 없으면 null
    budget: int | None
    reason: str
    source: str | None


@strawberry.type(name="Profile")
class ProfileType:
    department: DepartmentType
    admission_year: int
    grade: int
    mileage_budget: int
    mileage_budget_edited: bool
    double_majors: list[DepartmentType]
    minors: list[DepartmentType]


@strawberry.type
class Me:
    email: str
    profile: ProfileType | None


@strawberry.input
class ProfileInputType:
    department_id: str
    admission_year: int
    grade: int
    mileage_budget: int
    double_major_ids: list[str] = strawberry.field(default_factory=list)
    minor_ids: list[str] = strawberry.field(default_factory=list)


@strawberry.input
class SignUpInput:
    # 이메일 앞부분 (@yonsei.ac.kr 앞)
    email_id: str
    department_id: str
    admission_year: int
    grade: int
    mileage_budget: int
    double_major_ids: list[str] = strawberry.field(default_factory=list)
    minor_ids: list[str] = strawberry.field(default_factory=list)


@strawberry.type(name="SemesterStatus")
class SemesterStatusType:
    grade: int
    is_graduate: bool | None
    earned_credits: int | None
    prev_earned_credits: int | None
    prev_allowed_credits: int | None
    # 엔진 요청 creditCompletionRate: 지금까지 딴 학점 / 졸업학점. 계산할 수 없으면 null
    credit_completion_rate: float | None
    # 엔진 요청 earnedBefPerAllowed: 직전 학기에 딴 학점 / 직전 학기 최대 수강 학점
    earned_bef_per_allowed: float | None


@strawberry.type
class CurrentSemester:
    year: int
    term: int
    # 저장한 적이 없으면 null
    status: SemesterStatusType | None
    # 소속과 학번으로 찾은 졸업학점. 편람에 없으면 null
    graduation_credits: int | None
    graduation_reason: str
    # 저장한 적이 없을 때 화면에 먼저 채울 학년 (내 정보의 학년)
    profile_grade: int | None


@strawberry.input
class SemesterStatusInput:
    grade: int
    is_graduate: bool | None = None
    earned_credits: int | None = None
    prev_earned_credits: int | None = None
    prev_allowed_credits: int | None = None


def _status(row: SemesterStatus, graduation_credits: int | None) -> SemesterStatusType:
    return SemesterStatusType(
        grade=row.grade,
        is_graduate=row.is_graduate,
        earned_credits=row.earned_credits,
        prev_earned_credits=row.prev_earned_credits,
        prev_allowed_credits=row.prev_allowed_credits,
        credit_completion_rate=ratio(row.earned_credits, graduation_credits),
        earned_bef_per_allowed=ratio(row.prev_earned_credits, row.prev_allowed_credits),
    )


@strawberry.type
class CourseOption:
    course_code_id: int
    code: str
    title: str
    credits: float
    classification: str
    # 학생 학과와 이어지지 않는 개설 학과(교양 등)는 null
    department_name: str | None
    is_my_major: bool


@strawberry.type
class SelectedCourse:
    course: CourseOption
    # required(꼭), wanted(듣고 싶음), optional(되면 좋음), excluded(빼 주세요)
    level: str
    is_retake: bool


@strawberry.type
class AreaOption:
    # 이수구분 약칭 (예: 대교)
    name: str
    # 풀어 쓴 이름 (예: 대학교양)
    label: str
    # 고를 수 있는 과목 수. 전공 영역은 내 전공 과목만 센다
    course_count: int
    is_major: bool


@strawberry.type
class AreaChoice:
    area: str
    count: int


@strawberry.type
class CoursePlan:
    year: int
    term: int
    # 1단계를 저장했는가. 아니면 화면은 1단계로 보낸다
    has_status: bool
    # 과목 목록을 가져온 학기
    list_year: int | None
    list_term: int | None
    max_credits: int
    selected: list[SelectedCourse]
    suggestions: list[CourseOption]
    areas: list[AreaOption]
    selected_areas: list[AreaChoice]


@strawberry.input
class CourseChoiceInput:
    course_code_id: int
    title: str
    level: str
    is_retake: bool = False


@strawberry.type(name="TimeSlot")
class TimeSlotType:
    # 0 = 월 ... 5 = 토
    day: int
    # 1 부터
    period: int
    # blocked(수업 불가), avoid(피하고 싶음), prefer(좋음)
    # 과목 시간이면 class(수업), online(다른 수업과 겹쳐도 되는 동영상 강의 칸)
    kind: str


@strawberry.type
class TimePlan:
    year: int
    term: int
    # 1단계를 저장했는가. 아니면 화면은 1단계로 보낸다
    has_status: bool
    # 이번 학기 값이 없어 지난 학기 값을 채웠는가
    from_previous: bool
    slots: list[TimeSlotType]
    free_days: list[int]
    keep_meal_time: bool
    max_classes_per_day: int | None
    max_consecutive: int | None


@strawberry.type
class PriorityPlan:
    year: int
    term: int
    has_status: bool
    # 이번 학기 값이 없어 지난 학기 값을 채웠는가
    from_previous: bool
    # 중요한 순서: admission, rating(학생 선호도), location, time, free_day
    priorities: list[str]
    # top_first(중요한 과목 확실히) 또는 balanced(골고루 붙기)
    allocation: str
    # front(앞, 정문 쪽), back(뒤, 후문 쪽). null 이면 어디든
    anchor: str | None


@strawberry.type
class TimetableCourse:
    course_code_id: int
    division: int
    title: str
    credits: float
    times: list[TimeSlotType]
    building: int | None
    # 학정 번호 (예: MAT2103), 실습 분반 (없으면 0)
    code: str
    practice_division: int
    # 교수 이름. 빈 목록이면 미정
    professors: list[str]
    # 강의실 이름 (수업 시간 순서. 예: 대우관 301, 동영상콘텐츠). 빈 목록이면 미정
    rooms: list[str]
    # 어디서 왔나: required(꼭), wanted(듣고 싶음), optional(되면 좋음),
    # area(영역), filler(연픽이 채움), manual(직접 넣음)
    source: str


@strawberry.type
class ScorePart:
    # coverage(담은 비율), admission, rating, location, time, free_day
    name: str
    value: float


@strawberry.type
class TimetableCandidate:
    score: float
    credits: float
    courses: list[TimetableCourse]
    parts: list[ScorePart]
    # 깎인 이유 (예: 화 점심)
    penalties: list[str]


@strawberry.type
class TimetablePrep:
    # 시간표를 바로 찾을 수 있는가 (문제 없음 + 강의 시간 데이터 있음)
    ready: bool
    # 학생이 고쳐야 할 것
    problems: list[str]
    # 서비스 쪽 사정 (예: 강의 시간 데이터가 아직 없음)
    notices: list[str]
    summary: list[str]
    # 엔진 요청 TimetableRequest 를 JSON 으로
    request: JSON
    # 시간표 후보 (점수 순)
    candidates: list[TimetableCandidate]
    # 후보가 없을 때 이유
    search_reason: str | None


@strawberry.type
class TimetableDraft:
    id: int
    # 목록에 보이는 이름 (예: "1안 수정")
    name: str
    year: int
    term: int
    courses: list[TimetableCourse]
    # 시작한 후보 번호 (1안 = 1). 직접 만들었으면 null
    candidate: int | None
    # 마일리지 배분 단계로 넘겼는가
    confirmed: bool
    credits: float
    # 2단계에서 정한 최대 학점
    max_credits: int
    updated_at: datetime
    # 6단계에서 저장한 마일리지 합. 저장한 적이 없으면 null
    saved_mileage: int | None


@strawberry.type
class MileageCourse:
    course_code_id: int
    division: int
    # 실습 분반 (없으면 0)
    practice_division: int
    title: str
    credits: float
    source: str
    times: list[TimeSlotType]
    # 이 과목에 걸 수 있는 최대 마일리지
    cap: int
    weight: float
    is_in_major: bool
    is_first: bool
    # 모델이 추천한 마일리지 (0 이면 신청하지 않음)
    recommended: int
    # 1~36점을 걸 때의 합격 확률. curve[m - 1] 이 m 점의 확률. 예측하지 않은 과목은 빈 목록
    curve: list[float]
    # 저장한 마일리지. 저장한 적이 없으면 null
    saved: int | None
    # predicted (예측함) | no_record (공식 마일리지 기록 없음) | new (새로 개설된 과목)
    # no_record 와 new 는 자동 배분에서 빼고 (0점) 학생이 직접 넣는다
    record: str
    # 예측에 쓴 개설 정보의 학기 (예: "2025-1"). 예측하지 않았으면 null
    based_on: str | None


@strawberry.type
class MileageBid:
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


@strawberry.type
class MileageRecord:
    # 학기 (예: "2025-1")
    semester: str
    # 실습 분반 (없으면 0)
    practice_division: int
    professors: list[str]
    capacity: int
    max_mileage: int
    # 전공자 정원
    major_quota: int | None
    # 신청 기록 전부. 마일리지 높은 순, 같으면 합격이 먼저
    bids: list[MileageBid]


@strawberry.type
class MileagePlan:
    budget: int
    # 이번 학기 (예: "2026-2")
    semester: str
    max_per_course: int
    courses: list[MileageCourse]
    # 모르는 동점 조건을 기준 학생 값으로 채운 항목 (예: 총 이수 비율)
    standard_used: list[str]


@strawberry.input
class MileageInput:
    course_code_id: int
    division: int
    mileage: int
    # 실습 분반 (없으면 0)
    practice_division: int = 0


@strawberry.input
class DraftSectionInput:
    course_code_id: int
    division: int
    source: str = "manual"
    # 실습 분반 (없으면 0)
    practice_division: int = 0


@strawberry.input
class TimeSlotInput:
    day: int
    period: int
    kind: str


@strawberry.input
class TimePlanInput:
    slots: list[TimeSlotInput]
    free_days: list[int]
    keep_meal_time: bool = False
    max_classes_per_day: int | None = None
    max_consecutive: int | None = None


@strawberry.input
class AreaChoiceInput:
    area: str
    count: int


def _option(o: plan.CourseOption) -> CourseOption:
    return CourseOption(
        course_code_id=o.course_code_id,
        code=o.code,
        title=o.title,
        credits=o.credits,
        classification=o.classification,
        department_name=o.department_name,
        is_my_major=o.is_my_major,
    )


def _slots(times, overlap_times) -> list[TimeSlotType]:
    """과목 시간 → 화면용 칸. 겹쳐도 되는 칸은 kind 가 online."""
    return [TimeSlotType(day=t.day, period=t.period, kind="class") for t in times] + [
        TimeSlotType(day=t.day, period=t.period, kind="online") for t in overlap_times
    ]


def _course(section, title: str, source: str, detail=None) -> TimetableCourse:
    return TimetableCourse(
        code=detail.code if detail else str(section.course_code),
        practice_division=section.practice_division,
        professors=detail.professors if detail else [],
        rooms=detail.rooms if detail else [],
        course_code_id=section.course_code,
        division=section.division,
        title=title,
        credits=section.credits,
        times=_slots(section.times, section.overlap_times),
        building=section.building,
        source=source,
    )


async def _draft(info: Info[Context, None], user: User, row) -> TimetableDraft:
    db = info.context.session
    year, term = target_semester()
    shown = await drafts.details(db, drafts.entries_of(row))
    status = await db.get(SemesterStatus, (user.id, semester_number(year, term)))
    return TimetableDraft(
        id=row.id,
        name=row.name,
        year=year,
        term=term,
        courses=[_course(x.section, x.title, x.entry.source, x.detail) for x in shown],
        candidate=row.candidate,
        confirmed=row.confirmed,
        credits=sum(x.section.credits for x in shown),
        max_credits=(status.max_credits if status else None) or plan.DEFAULT_MAX_CREDITS,
        updated_at=row.updated_at,
        saved_mileage=(
            sum(x["mileage"] for x in saved)
            if (saved := [x for x in row.sections or [] if x.get("mileage") is not None])
            else None
        ),
    )


async def _require_user(info: Info[Context, None]) -> User:
    request, _ = _http(info)
    user = await current_user(info.context.session, request)
    if user is None:
        raise BusinessException("로그인해 주세요.", "UNAUTHENTICATED")
    return user


async def _graduation_credits(info: Info[Context, None], user: User):
    if user.profile is None:
        return None, "내 정보가 없어요."
    result = await find_graduation_credits(
        info.context.session, user.profile.department_id, user.profile.admission_year
    )
    return result.credits, result.reason


async def _engine_ids(info: Info[Context, None]) -> dict[str, int]:
    rows = await info.context.session.execute(
        select(OfferingUnit.department_id, OfferingUnit.id).where(
            OfferingUnit.department_id.is_not(None)
        )
    )
    return {department_id: engine_id for department_id, engine_id in rows.all()}


def _department(d: Department, engine_ids: dict[str, int]) -> DepartmentType:
    return DepartmentType(
        id=d.id, name=d.name, college_id=d.college_id, engine_department_id=engine_ids.get(d.id)
    )


async def _me(info: Info[Context, None], user: User) -> Me:
    profile = user.profile
    if profile is None:
        return Me(email=user.email, profile=None)
    ids = [profile.department_id, *(m.department_id for m in profile.majors)]
    departments = {
        d.id: d
        for d in (
            await info.context.session.execute(select(Department).where(Department.id.in_(ids)))
        ).scalars()
    }
    engine_ids = await _engine_ids(info)

    def pick(kind: str) -> list[DepartmentType]:
        return [
            _department(departments[m.department_id], engine_ids)
            for m in profile.majors
            if m.kind == kind
        ]

    return Me(
        email=user.email,
        profile=ProfileType(
            department=_department(departments[profile.department_id], engine_ids),
            admission_year=profile.admission_year,
            grade=profile.grade,
            mileage_budget=profile.mileage_budget,
            mileage_budget_edited=profile.mileage_budget_edited,
            double_majors=pick("double"),
            minors=pick("minor"),
        ),
    )


def _http(info: Info[Context, None]) -> tuple[Request, Response]:
    return cast(Request, info.context.request), cast(Response, info.context.response)


@strawberry.type
class Query:
    @strawberry.field
    def health(self) -> str:
        return "ok"

    @strawberry.field(description="단과대학과 그 안의 학과. 수강편람 순서")
    async def colleges(self, info: Info[Context, None]) -> list[CollegeType]:
        session = info.context.session
        colleges = (
            await session.execute(
                select(College).options(selectinload(College.departments)).order_by(College.sort)
            )
        ).scalars()
        engine_ids = await _engine_ids(info)
        return [
            CollegeType(
                id=c.id,
                name=c.name,
                departments=[_department(d, engine_ids) for d in c.departments],
            )
            for c in colleges
        ]

    @strawberry.field(description="학과, 학번(입학 연도), 학년으로 찾은 마일리지 총량")
    async def mileage_budget(
        self, info: Info[Context, None], department_id: str, admission_year: int, grade: int
    ) -> MileageBudget | None:
        result = await find_budget(info.context.session, department_id, admission_year, grade)
        if result is None:
            return None
        return MileageBudget(budget=result.budget, reason=result.reason, source=result.source)

    @strawberry.field(description="로그인한 학생. 로그인하지 않았으면 null")
    async def me(self, info: Info[Context, None]) -> Me | None:
        request, _ = _http(info)
        user = await current_user(info.context.session, request)
        return await _me(info, user) if user else None

    @strawberry.field(description="2단계 화면에 필요한 값. 로그인해야 한다")
    async def course_plan(self, info: Info[Context, None]) -> CoursePlan:
        user = await _require_user(info)
        db = info.context.session
        year, term = target_semester()
        status = await db.get(SemesterStatus, (user.id, semester_number(year, term)))
        listed = await plan.reference_semester(db)
        grade = status.grade if status else (user.profile.grade if user.profile else 1)
        return CoursePlan(
            year=year,
            term=term,
            has_status=status is not None,
            list_year=(listed + 1) // 2 if listed else None,
            list_term=(1 if listed % 2 else 2) if listed else None,
            max_credits=(status and status.max_credits) or plan.DEFAULT_MAX_CREDITS,
            selected=[
                SelectedCourse(course=_option(o), level=row.level, is_retake=row.is_retake)
                for row, o in await plan.selected(db, user)
            ],
            suggestions=[_option(o) for o in await plan.suggestions(db, user, grade)],
            areas=[
                AreaOption(
                    name=a.name, label=a.label, course_count=a.course_count, is_major=a.is_major
                )
                for a in await plan.areas(db, user)
            ],
            selected_areas=[
                AreaChoice(area=a.area, count=a.count) for a in await plan.selected_areas(db, user)
            ],
        )

    @strawberry.field(description="4단계 화면에 필요한 값. 로그인해야 한다")
    async def priority_plan(self, info: Info[Context, None]) -> PriorityPlan:
        user = await _require_user(info)
        db = info.context.session
        year, term = target_semester()
        status = await db.get(SemesterStatus, (user.id, semester_number(year, term)))
        saved, from_previous = await ranking.load(db, user)
        return PriorityPlan(
            year=year,
            term=term,
            has_status=status is not None,
            from_previous=from_previous,
            priorities=saved.priorities,
            allocation=saved.allocation,
            anchor=saved.anchor,
        )

    @strawberry.field(description="3단계 화면에 필요한 값. 로그인해야 한다")
    async def time_plan(self, info: Info[Context, None]) -> TimePlan:
        user = await _require_user(info)
        db = info.context.session
        year, term = target_semester()
        status = await db.get(SemesterStatus, (user.id, semester_number(year, term)))
        saved, from_previous = await times.load(db, user)
        saved = saved or times.TimePlan()
        return TimePlan(
            year=year,
            term=term,
            has_status=status is not None,
            from_previous=from_previous,
            slots=[TimeSlotType(day=t.day, period=t.period, kind=t.kind) for t in saved.slots],
            free_days=saved.free_days,
            keep_meal_time=saved.keep_meal_time,
            max_classes_per_day=saved.max_classes_per_day,
            max_consecutive=saved.max_consecutive,
        )

    @strawberry.field(
        description="과목 이름이나 학정 번호로 찾는다 (두 글자 이상). 로그인해야 한다"
    )
    async def search_courses(self, info: Info[Context, None], query: str) -> list[CourseOption]:
        user = await _require_user(info)
        return [_option(o) for o in await plan.search(info.context.session, user, query)]

    @strawberry.field(description="이번 학기에 만든 시간표들 (최근에 고친 것부터). 로그인해야 한다")
    async def timetable_drafts(self, info: Info[Context, None]) -> list[TimetableDraft]:
        user = await _require_user(info)
        return [
            await _draft(info, user, row)
            for row in await drafts.list_for(info.context.session, user)
        ]

    @strawberry.field(description="내 시간표 하나. 로그인해야 한다")
    async def timetable_draft(self, info: Info[Context, None], id: int) -> TimetableDraft:
        user = await _require_user(info)
        return await _draft(info, user, await drafts.get(info.context.session, user, id))

    @strawberry.field(
        description=(
            "저장하지 않고 점검만 한 시간표 (id 0). 후보를 고른 뒤 편집 화면을 나가기 전까지 쓴다."
            " 로그인해야 한다"
        )
    )
    async def timetable_draft_preview(
        self,
        info: Info[Context, None],
        sections: list[DraftSectionInput],
        candidate: int | None = None,
    ) -> TimetableDraft:
        user = await _require_user(info)
        row = await drafts.preview(
            info.context.session,
            user,
            [
                drafts.Entry(x.course_code_id, x.division, x.source, x.practice_division)
                for x in sections
            ],
            candidate,
        )
        return await _draft(info, user, row)

    @strawberry.field(
        description="한 분반의 지난 학기 공식 마일리지 결과. 최근 학기부터. 로그인해야 한다"
    )
    async def mileage_history(
        self, info: Info[Context, None], course_code_id: int, division: int
    ) -> list[MileageRecord]:
        await _require_user(info)
        rows = await mileages.history(info.context.session, course_code_id, division)
        return [
            MileageRecord(
                **{**vars(r), "bids": [MileageBid(**vars(b)) for b in r.bids]},
            )
            for r in rows
        ]

    @strawberry.field(
        description="확정한 시간표의 마일리지 추천과 합격 확률 곡선 (bet SOTA). 로그인해야 한다"
    )
    async def mileage_plan(self, info: Info[Context, None], timetable_id: int) -> MileagePlan:
        user = await _require_user(info)
        result = await mileages.plan_for(info.context.session, user, timetable_id)
        return MileagePlan(
            budget=result.budget,
            max_per_course=mileages.MAX_PER_COURSE,
            courses=[
                MileageCourse(
                    course_code_id=r.course_code_id,
                    division=r.division,
                    practice_division=r.practice_division,
                    title=r.title,
                    credits=r.credits,
                    source=r.source,
                    times=_slots(r.times, r.overlap_times),
                    cap=r.cap,
                    weight=r.weight,
                    is_in_major=r.is_in_major,
                    is_first=r.is_first,
                    recommended=r.recommended,
                    curve=r.curve,
                    saved=r.saved,
                    record=r.record,
                    based_on=r.based_on,
                )
                for r in result.rows
            ],
            standard_used=result.standard_used,
            semester=result.semester,
        )

    @strawberry.field(description="한 과목의 분반과 강의 시간. 로그인해야 한다")
    async def course_sections(
        self, info: Info[Context, None], course_code_id: int
    ) -> list[TimetableCourse]:
        await _require_user(info)
        return [
            _course(x.section, x.title, "manual", x.detail)
            for x in await drafts.divisions(info.context.session, course_code_id)
        ]

    @strawberry.field(description="다음에 수강신청할 학기와 그 학기에 적은 정보. 로그인해야 한다")
    async def current_semester(self, info: Info[Context, None]) -> CurrentSemester:
        user = await _require_user(info)
        year, term = target_semester()
        row = await info.context.session.get(SemesterStatus, (user.id, semester_number(year, term)))
        credits, reason = await _graduation_credits(info, user)
        return CurrentSemester(
            year=year,
            term=term,
            status=_status(row, credits) if row else None,
            graduation_credits=credits,
            graduation_reason=reason,
            profile_grade=user.profile.grade if user.profile else None,
        )


@strawberry.type
class Mutation:
    @strawberry.mutation(
        description="연세 메일로 6자리 인증 코드를 보낸다. purpose: sign_up(가입), log_in(로그인)"
    )
    async def request_email_code(
        self, info: Info[Context, None], email_id: str, purpose: str
    ) -> bool:
        request, _ = _http(info)
        rate_limit.check(request, "request_email_code", limit=5, window_seconds=600)
        db = info.context.session
        await request_code(db, email_id, purpose)
        await db.commit()
        return True

    @strawberry.mutation(description="메일로 받은 인증 코드를 확인하고 계정을 만든 뒤 로그인한다")
    async def sign_up(self, info: Info[Context, None], input: SignUpInput, code: str) -> Me:
        request, response = _http(info)
        rate_limit.check(request, "sign_up", limit=10, window_seconds=600)
        db = info.context.session
        user = await sign_up(
            db,
            SignUp(
                email_id=input.email_id,
                department_id=input.department_id,
                admission_year=input.admission_year,
                grade=input.grade,
                mileage_budget=input.mileage_budget,
                double_major_ids=list(input.double_major_ids),
                minor_ids=list(input.minor_ids),
            ),
            code,
        )
        await start_session(db, user.id, response)
        await db.commit()
        user = await current_user_by_id(info, user.id)
        return await _me(info, user)

    @strawberry.mutation(
        description="이메일로 로그인한다. 메일 인증 전에 만든 계정만 처음 한 번 code 가 필요하다"
        " (없으면 EMAIL_NOT_VERIFIED 오류)"
    )
    async def log_in(self, info: Info[Context, None], email_id: str, code: str | None = None) -> Me:
        request, response = _http(info)
        rate_limit.check(request, "log_in", limit=10, window_seconds=600)
        db = info.context.session
        user = await log_in(db, email_id, code)
        await start_session(db, user.id, response)
        await db.commit()
        user = await current_user_by_id(info, user.id)
        return await _me(info, user)

    @strawberry.mutation(
        description="내 정보 (학과, 학번, 학년, 마일리지 총량, 이중전공, 부전공) 를 고친다."
        " 이메일은 고칠 수 없다"
    )
    async def update_profile(self, info: Info[Context, None], input: ProfileInputType) -> Me:
        user = await _require_user(info)
        db = info.context.session
        await update_profile(
            db,
            user,
            ProfileInput(
                department_id=input.department_id,
                admission_year=input.admission_year,
                grade=input.grade,
                mileage_budget=input.mileage_budget,
                double_major_ids=list(input.double_major_ids),
                minor_ids=list(input.minor_ids),
            ),
        )
        await db.commit()
        user = await current_user_by_id(info, user.id)
        return await _me(info, user)

    @strawberry.mutation(description="이번 학기 정보를 저장한다. 학년 말고는 비워도 된다")
    async def save_semester_status(
        self, info: Info[Context, None], input: SemesterStatusInput
    ) -> SemesterStatusType:
        user = await _require_user(info)
        db = info.context.session
        row = await save_status(
            db,
            user,
            StatusInput(
                grade=input.grade,
                is_graduate=input.is_graduate,
                earned_credits=input.earned_credits,
                prev_earned_credits=input.prev_earned_credits,
                prev_allowed_credits=input.prev_allowed_credits,
            ),
        )
        credits, _ = await _graduation_credits(info, user)
        result = _status(row, credits)
        await db.commit()
        return result

    @strawberry.mutation(description="2단계에서 고른 과목, 영역, 최대 학점을 저장한다")
    async def save_course_plan(
        self,
        info: Info[Context, None],
        courses: list[CourseChoiceInput],
        max_credits: int,
        areas: list[AreaChoiceInput] | None = None,
    ) -> bool:
        user = await _require_user(info)
        db = info.context.session
        await plan.save(
            db,
            user,
            [plan.Choice(c.course_code_id, c.title, c.level, c.is_retake) for c in courses],
            [plan.AreaChoice(a.area, a.count) for a in areas or []],
            max_credits,
        )
        await db.commit()
        return True

    @strawberry.mutation(description="3단계에서 고른 시간 조건을 저장한다")
    async def save_time_plan(self, info: Info[Context, None], input: TimePlanInput) -> bool:
        user = await _require_user(info)
        db = info.context.session
        await times.save(
            db,
            user,
            times.TimePlan(
                slots=[times.Slot(t.day, t.period, t.kind) for t in input.slots],
                free_days=list(input.free_days),
                keep_meal_time=input.keep_meal_time,
                max_classes_per_day=input.max_classes_per_day,
                max_consecutive=input.max_consecutive,
            ),
        )
        await db.commit()
        return True

    @strawberry.mutation(description="4단계에서 정한 중요한 순서와 배분 방식을 저장한다")
    async def save_priority_plan(
        self,
        info: Info[Context, None],
        priorities: list[str],
        allocation: str,
        anchor: str | None = None,
    ) -> bool:
        user = await _require_user(info)
        db = info.context.session
        await ranking.save(db, user, ranking.PriorityPlan(list(priorities), allocation, anchor))
        await db.commit()
        return True

    @strawberry.mutation(description="저장한 1~4단계 입력으로 시간표 엔진의 요청을 만들고 점검한다")
    async def prepare_timetable(self, info: Info[Context, None]) -> TimetablePrep:
        user = await _require_user(info)
        built = await engine_request.build(info.context.session, user)
        result = engine_request.search(built)
        by_key = {x.key: x for x in built.sections}
        candidates = [
            TimetableCandidate(
                score=c.score,
                credits=c.credits,
                courses=[
                    _course(
                        by_key[k],
                        built.titles.get(k, str(k[0])),
                        built.sources.get(k[0], "filler"),
                        built.details.get(k),
                    )
                    for k in c.sections
                ],
                parts=[ScorePart(name=n, value=round(v, 3)) for n, v in c.parts.items()],
                penalties=c.penalties,
            )
            for c in result.candidates
        ]
        notices = []
        if not built.has_times:
            notices.append("이번 학기 분반의 강의 시간이 없어서 시간표를 찾을 수 없어요.")
        return TimetablePrep(
            ready=not built.problems and built.has_times,
            problems=built.problems,
            notices=notices,
            summary=built.summary,
            request=engine_request.to_json(built.request),
            candidates=candidates,
            search_reason=result.reason,
        )

    @strawberry.mutation(
        description=(
            "새 시간표를 만든다 (후보에서 고르면 candidate 에 후보 번호). 학기에 5개까지."
            " 분반 구성이 같은 시간표가 있으면 그것을 저장해 돌려준다."
            " confirm 이면 마일리지 배분으로 넘긴다"
        )
    )
    async def create_timetable_draft(
        self,
        info: Info[Context, None],
        sections: list[DraftSectionInput],
        candidate: int | None = None,
        confirm: bool = False,
    ) -> TimetableDraft:
        user = await _require_user(info)
        db = info.context.session
        row = await drafts.create(
            db,
            user,
            [
                drafts.Entry(x.course_code_id, x.division, x.source, x.practice_division)
                for x in sections
            ],
            candidate,
            confirm,
        )
        result = await _draft(info, user, row)
        await db.commit()
        return result

    @strawberry.mutation(
        description="고치는 시간표를 저장한다. confirm 이면 마일리지 배분 단계로 넘긴다"
    )
    async def save_timetable_draft(
        self,
        info: Info[Context, None],
        id: int,
        sections: list[DraftSectionInput],
        confirm: bool = False,
    ) -> TimetableDraft:
        user = await _require_user(info)
        db = info.context.session
        row = await drafts.save(
            db,
            user,
            id,
            [
                drafts.Entry(x.course_code_id, x.division, x.source, x.practice_division)
                for x in sections
            ],
            confirm,
        )
        result = await _draft(info, user, row)
        await db.commit()
        return result

    @strawberry.mutation(description="시간표 이름을 바꾼다")
    async def rename_timetable_draft(
        self, info: Info[Context, None], id: int, name: str
    ) -> TimetableDraft:
        user = await _require_user(info)
        db = info.context.session
        row = await drafts.rename(db, user, id, name)
        result = await _draft(info, user, row)
        await db.commit()
        return result

    @strawberry.mutation(description="시간표를 지운다")
    async def delete_timetable_draft(self, info: Info[Context, None], id: int) -> bool:
        user = await _require_user(info)
        db = info.context.session
        await drafts.delete(db, user, id)
        await db.commit()
        return True

    @strawberry.mutation(description="6단계에서 고친 과목별 마일리지를 그 시간표에 저장한다")
    async def save_mileage(
        self, info: Info[Context, None], timetable_id: int, bids: list[MileageInput]
    ) -> bool:
        user = await _require_user(info)
        db = info.context.session
        await mileages.save(
            db,
            user,
            timetable_id,
            {(b.course_code_id, b.division, b.practice_division): b.mileage for b in bids},
        )
        await db.commit()
        return True

    @strawberry.mutation(
        description="계정과 그 계정의 모든 기록을 지우고 로그아웃한다."
        " email_id 는 확인용으로 다시 적은 이메일 아이디 (@yonsei.ac.kr 앞)"
    )
    async def delete_account(self, info: Info[Context, None], email_id: str) -> bool:
        user = await _require_user(info)
        request, response = _http(info)
        db = info.context.session
        await delete_account(db, user, email_id)
        await end_session(db, request, response)
        await db.commit()
        return True

    @strawberry.mutation(description="로그아웃한다")
    async def log_out(self, info: Info[Context, None]) -> bool:
        request, response = _http(info)
        db = info.context.session
        await end_session(db, request, response)
        await db.commit()
        return True


async def current_user_by_id(info: Info[Context, None], user_id: str) -> User:
    return (
        await info.context.session.execute(
            select(User)
            .where(User.id == user_id)
            .options(selectinload(User.profile).selectinload(Profile.majors))
            .execution_options(populate_existing=True)
        )
    ).scalar_one()


def _should_mask(error) -> bool:
    # 학생에게 보여 줄 오류(BusinessException, code 가 있음)와 입력 형식 오류는 그대로,
    # 그 밖의 서버 오류는 내용을 숨긴다
    if error.original_error is None:
        return False
    return not (error.extensions and "code" in error.extensions)


class _Schema(strawberry.Schema):
    def process_errors(self, errors, execution_context=None) -> None:
        # 학생에게 보여 주려고 일부러 낸 오류 (BusinessException) 는
        # 서버 로그에 traceback 을 남기지 않는다
        unexpected = [e for e in errors if not isinstance(e.original_error, BusinessException)]
        if unexpected:
            super().process_errors(unexpected, execution_context)


schema = _Schema(
    query=Query,
    mutation=Mutation,
    extensions=[MaskErrors(should_mask_error=_should_mask, error_message="서버 오류가 났어요.")],
)
