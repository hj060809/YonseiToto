"""편람 GraphQL 타입."""

import strawberry
from sqlalchemy import select
from strawberry.types import Info

from libs.database.models.catalog import Department, OfferingUnit
from libs.graphql import Context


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


async def department_engine_ids(info: Info[Context, None]) -> dict[str, int]:
    rows = await info.context.session.execute(
        select(OfferingUnit.department_id, OfferingUnit.id).where(
            OfferingUnit.department_id.is_not(None)
        )
    )
    return {department_id: engine_id for department_id, engine_id in rows.all()}


def to_department(d: Department, engine_ids: dict[str, int]) -> DepartmentType:
    return DepartmentType(
        id=d.id, name=d.name, college_id=d.college_id, engine_department_id=engine_ids.get(d.id)
    )
