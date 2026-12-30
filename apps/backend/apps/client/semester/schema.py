"""이번 학기 정보 API."""

import strawberry
from strawberry.types import Info

from apps.client.catalog.graduation import find_graduation_credits
from apps.client.semester.service import StatusInput, save_status, semester_number, target_semester
from apps.client.semester.types import (
    CurrentSemester,
    SemesterStatusInput,
    SemesterStatusType,
    to_status,
)
from libs.auth import require_user
from libs.database.models.account import User
from libs.database.models.semester import SemesterStatus
from libs.graphql import Context


async def graduation_credits(info: Info[Context, None], user: User):
    if user.profile is None:
        return None, "내 정보가 없어요."
    result = await find_graduation_credits(
        info.context.session, user.profile.department_id, user.profile.admission_year
    )
    return result.credits, result.reason


@strawberry.type
class SemesterQuery:
    @strawberry.field(description="다음에 수강신청할 학기와 그 학기에 적은 정보. 로그인해야 한다")
    async def current_semester(self, info: Info[Context, None]) -> CurrentSemester:
        user = await require_user(info)
        year, term = target_semester()
        row = await info.context.session.get(SemesterStatus, (user.id, semester_number(year, term)))
        credits, reason = await graduation_credits(info, user)
        return CurrentSemester(
            year=year,
            term=term,
            status=to_status(row, credits, user.profile) if row else None,
            graduation_credits=credits,
            graduation_reason=reason,
            profile_grade=user.profile.grade if user.profile else None,
        )


@strawberry.type
class SemesterMutation:
    @strawberry.mutation(
        description="이번 학기 정보를 저장한다. 모두 비워도 된다."
        " 학년과 졸업·수료 신청은 내 정보(프로필)의 값을 쓴다"
    )
    async def save_semester_status(
        self, info: Info[Context, None], input: SemesterStatusInput
    ) -> SemesterStatusType:
        user = await require_user(info)
        db = info.context.session
        row = await save_status(
            db,
            user,
            StatusInput(
                earned_credits=input.earned_credits,
                prev_earned_credits=input.prev_earned_credits,
                prev_allowed_credits=input.prev_allowed_credits,
                max_credits=input.max_credits,
            ),
        )
        credits, _ = await graduation_credits(info, user)
        result = to_status(row, credits, user.profile)
        await db.commit()
        return result
