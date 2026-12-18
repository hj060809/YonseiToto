"""이번 학기 정보 GraphQL 타입."""

import strawberry

from apps.client.semester.service import ratio
from libs.database.models.semester import SemesterStatus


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


def to_status(row: SemesterStatus, graduation_credits: int | None) -> SemesterStatusType:
    return SemesterStatusType(
        grade=row.grade,
        is_graduate=row.is_graduate,
        earned_credits=row.earned_credits,
        prev_earned_credits=row.prev_earned_credits,
        prev_allowed_credits=row.prev_allowed_credits,
        credit_completion_rate=ratio(row.earned_credits, graduation_credits),
        earned_bef_per_allowed=ratio(row.prev_earned_credits, row.prev_allowed_credits),
    )
