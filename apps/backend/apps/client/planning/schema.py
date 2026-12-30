"""2~4단계 API: 과목 선택, 시간 조건, 우선순위, 과목 검색."""

import strawberry
from strawberry.types import Info

from apps.client.planning import courses as plan
from apps.client.planning import priorities as ranking
from apps.client.planning import times
from apps.client.planning.types import (
    AreaChoice,
    AreaChoiceInput,
    AreaOption,
    CourseChoiceInput,
    CourseOption,
    CoursePlan,
    PriorityPlan,
    SelectedCourse,
    TimePlan,
    TimePlanInput,
    TimeSlotType,
    to_option,
)
from apps.client.semester.service import semester_number, target_semester
from libs.auth import require_user
from libs.database.models.semester import SemesterStatus
from libs.graphql import Context


@strawberry.type
class PlanningQuery:
    @strawberry.field(description="2단계 화면에 필요한 값. 로그인해야 한다")
    async def course_plan(self, info: Info[Context, None]) -> CoursePlan:
        user = await require_user(info)
        db = info.context.session
        year, term = target_semester()
        status = await db.get(SemesterStatus, (user.id, semester_number(year, term)))
        listed = await plan.reference_semester(db)
        grade = user.profile.grade if user.profile else 1
        return CoursePlan(
            year=year,
            term=term,
            has_status=status is not None,
            list_year=(listed + 1) // 2 if listed else None,
            list_term=(1 if listed % 2 else 2) if listed else None,
            max_credits=(status and status.max_credits) or plan.DEFAULT_MAX_CREDITS,
            selected=[
                SelectedCourse(course=to_option(o), level=row.level, is_retake=row.is_retake)
                for row, o in await plan.selected(db, user)
            ],
            suggestions=[to_option(o) for o in await plan.suggestions(db, user, grade)],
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
        user = await require_user(info)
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
        user = await require_user(info)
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
        user = await require_user(info)
        return [to_option(o) for o in await plan.search(info.context.session, user, query)]


@strawberry.type
class PlanningMutation:
    @strawberry.mutation(
        description="2단계에서 고른 과목과 영역을 저장한다."
        " 최대 학점은 1단계(saveSemesterStatus)에서 정한다. maxCredits 는 예전 화면용"
    )
    async def save_course_plan(
        self,
        info: Info[Context, None],
        courses: list[CourseChoiceInput],
        max_credits: int | None = None,
        areas: list[AreaChoiceInput] | None = None,
    ) -> bool:
        user = await require_user(info)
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
        user = await require_user(info)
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
        user = await require_user(info)
        db = info.context.session
        await ranking.save(db, user, ranking.PriorityPlan(list(priorities), allocation, anchor))
        await db.commit()
        return True
