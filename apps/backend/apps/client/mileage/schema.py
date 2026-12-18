"""마일리지 API: 추천과 합격 확률, 지난 학기 공식 기록, 저장."""

import strawberry
from strawberry.types import Info

from apps.client.mileage import service as mileages
from apps.client.mileage.types import (
    MileageBid,
    MileageCourse,
    MileageInput,
    MileagePlan,
    MileageRecord,
)
from apps.client.timetable.types import to_slots
from libs.auth import require_user
from libs.graphql import Context


@strawberry.type
class MileageQuery:
    @strawberry.field(
        description="한 분반의 지난 학기 공식 마일리지 결과. 최근 학기부터. 로그인해야 한다"
    )
    async def mileage_history(
        self, info: Info[Context, None], course_code_id: int, division: int
    ) -> list[MileageRecord]:
        await require_user(info)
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
        user = await require_user(info)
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
                    times=to_slots(r.times, r.overlap_times),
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


@strawberry.type
class MileageMutation:
    @strawberry.mutation(description="6단계에서 고친 과목별 마일리지를 그 시간표에 저장한다")
    async def save_mileage(
        self, info: Info[Context, None], timetable_id: int, bids: list[MileageInput]
    ) -> bool:
        user = await require_user(info)
        db = info.context.session
        await mileages.save(
            db,
            user,
            timetable_id,
            {(b.course_code_id, b.division, b.practice_division): b.mileage for b in bids},
        )
        await db.commit()
        return True
