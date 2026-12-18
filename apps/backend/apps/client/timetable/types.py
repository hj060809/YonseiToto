"""시간표 GraphQL 타입."""

from datetime import datetime

import strawberry
from strawberry.scalars import JSON
from strawberry.types import Info

from apps.client.planning import courses as plan
from apps.client.planning.types import TimeSlotType
from apps.client.semester.service import semester_number, target_semester
from apps.client.timetable import draft as drafts
from libs.database.models.account import User
from libs.database.models.semester import SemesterStatus
from libs.graphql import Context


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


@strawberry.input
class DraftSectionInput:
    course_code_id: int
    division: int
    source: str = "manual"
    # 실습 분반 (없으면 0)
    practice_division: int = 0


def to_slots(times, overlap_times) -> list[TimeSlotType]:
    """과목 시간 → 화면용 칸. 겹쳐도 되는 칸은 kind 가 online."""
    return [TimeSlotType(day=t.day, period=t.period, kind="class") for t in times] + [
        TimeSlotType(day=t.day, period=t.period, kind="online") for t in overlap_times
    ]


def to_course(section, title: str, source: str, detail=None) -> TimetableCourse:
    return TimetableCourse(
        code=detail.code if detail else str(section.course_code),
        practice_division=section.practice_division,
        professors=detail.professors if detail else [],
        rooms=detail.rooms if detail else [],
        course_code_id=section.course_code,
        division=section.division,
        title=title,
        credits=section.credits,
        times=to_slots(section.times, section.overlap_times),
        building=section.building,
        source=source,
    )


async def to_draft(info: Info[Context, None], user: User, row) -> TimetableDraft:
    db = info.context.session
    year, term = target_semester()
    shown = await drafts.details(db, drafts.entries_of(row))
    status = await db.get(SemesterStatus, (user.id, semester_number(year, term)))
    return TimetableDraft(
        id=row.id,
        name=row.name,
        year=year,
        term=term,
        courses=[to_course(x.section, x.title, x.entry.source, x.detail) for x in shown],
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
