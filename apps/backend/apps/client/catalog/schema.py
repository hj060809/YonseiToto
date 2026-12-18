"""편람 API: 단과대학·학과 목록, 마일리지 총량."""

import strawberry
from sqlalchemy import select
from sqlalchemy.orm import selectinload
from strawberry.types import Info

from apps.client.catalog.budget import find_budget
from apps.client.catalog.types import (
    CollegeType,
    MileageBudget,
    department_engine_ids,
    to_department,
)
from libs.database.models.catalog import College
from libs.graphql import Context


@strawberry.type
class CatalogQuery:
    @strawberry.field(description="단과대학과 그 안의 학과. 수강편람 순서")
    async def colleges(self, info: Info[Context, None]) -> list[CollegeType]:
        session = info.context.session
        colleges = (
            await session.execute(
                select(College).options(selectinload(College.departments)).order_by(College.sort)
            )
        ).scalars()
        engine_ids = await department_engine_ids(info)
        return [
            CollegeType(
                id=c.id,
                name=c.name,
                departments=[to_department(d, engine_ids) for d in c.departments],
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
