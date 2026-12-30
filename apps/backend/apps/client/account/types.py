"""계정 GraphQL 타입."""

import strawberry
from sqlalchemy import select
from strawberry.types import Info

from apps.client.catalog.types import DepartmentType, department_engine_ids, to_department
from libs.database.models.account import User
from libs.database.models.catalog import Department
from libs.graphql import Context


@strawberry.type(name="Profile")
class ProfileType:
    department: DepartmentType
    admission_year: int
    grade: int
    # 이번 학기 졸업·수료 신청. 모르면 null
    is_graduate: bool | None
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
    is_graduate: bool | None = None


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
    is_graduate: bool | None = None


async def to_me(info: Info[Context, None], user: User) -> Me:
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
    engine_ids = await department_engine_ids(info)

    def pick(kind: str) -> list[DepartmentType]:
        return [
            to_department(departments[m.department_id], engine_ids)
            for m in profile.majors
            if m.kind == kind
        ]

    return Me(
        email=user.email,
        profile=ProfileType(
            department=to_department(departments[profile.department_id], engine_ids),
            admission_year=profile.admission_year,
            grade=profile.grade,
            is_graduate=profile.is_graduate,
            mileage_budget=profile.mileage_budget,
            mileage_budget_edited=profile.mileage_budget_edited,
            double_majors=pick("double"),
            minors=pick("minor"),
        ),
    )
