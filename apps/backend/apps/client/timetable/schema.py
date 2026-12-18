"""시간표 API: 후보 찾기, 저장한 시간표, 분반 목록."""

import strawberry
from strawberry.types import Info

from apps.client.timetable import draft as drafts
from apps.client.timetable import request as engine_request
from apps.client.timetable.types import (
    DraftSectionInput,
    ScorePart,
    TimetableCandidate,
    TimetableCourse,
    TimetableDraft,
    TimetablePrep,
    to_course,
    to_draft,
)
from libs.auth import require_user
from libs.graphql import Context


@strawberry.type
class TimetableQuery:
    @strawberry.field(description="이번 학기에 만든 시간표들 (최근에 고친 것부터). 로그인해야 한다")
    async def timetable_drafts(self, info: Info[Context, None]) -> list[TimetableDraft]:
        user = await require_user(info)
        return [
            await to_draft(info, user, row)
            for row in await drafts.list_for(info.context.session, user)
        ]

    @strawberry.field(description="내 시간표 하나. 로그인해야 한다")
    async def timetable_draft(self, info: Info[Context, None], id: int) -> TimetableDraft:
        user = await require_user(info)
        return await to_draft(info, user, await drafts.get(info.context.session, user, id))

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
        user = await require_user(info)
        row = await drafts.preview(
            info.context.session,
            user,
            [
                drafts.Entry(x.course_code_id, x.division, x.source, x.practice_division)
                for x in sections
            ],
            candidate,
        )
        return await to_draft(info, user, row)

    @strawberry.field(description="한 과목의 분반과 강의 시간. 로그인해야 한다")
    async def course_sections(
        self, info: Info[Context, None], course_code_id: int
    ) -> list[TimetableCourse]:
        await require_user(info)
        return [
            to_course(x.section, x.title, "manual", x.detail)
            for x in await drafts.divisions(info.context.session, course_code_id)
        ]


@strawberry.type
class TimetableMutation:
    @strawberry.mutation(description="저장한 1~4단계 입력으로 시간표 엔진의 요청을 만들고 점검한다")
    async def prepare_timetable(self, info: Info[Context, None]) -> TimetablePrep:
        user = await require_user(info)
        built = await engine_request.build(info.context.session, user)
        result = await engine_request.search(built)
        by_key = {x.key: x for x in built.sections}
        candidates = [
            TimetableCandidate(
                score=c.score,
                credits=c.credits,
                courses=[
                    to_course(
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
        user = await require_user(info)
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
        result = await to_draft(info, user, row)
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
        user = await require_user(info)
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
        result = await to_draft(info, user, row)
        await db.commit()
        return result

    @strawberry.mutation(description="시간표 이름을 바꾼다")
    async def rename_timetable_draft(
        self, info: Info[Context, None], id: int, name: str
    ) -> TimetableDraft:
        user = await require_user(info)
        db = info.context.session
        row = await drafts.rename(db, user, id, name)
        result = await to_draft(info, user, row)
        await db.commit()
        return result

    @strawberry.mutation(description="시간표를 지운다")
    async def delete_timetable_draft(self, info: Info[Context, None], id: int) -> bool:
        user = await require_user(info)
        db = info.context.session
        await drafts.delete(db, user, id)
        await db.commit()
        return True
