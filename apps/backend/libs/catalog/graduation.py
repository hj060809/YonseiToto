"""학과와 학번으로 졸업학점을 찾는다."""

from dataclasses import dataclass

from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from libs.catalog.budget import _in_range
from libs.db.models import Department, GraduationRule

NO_RULE = "수강편람에 이 소속의 졸업학점이 없어요."


@dataclass(frozen=True)
class GraduationResult:
    credits: int | None  # 편람에 없으면 None
    reason: str
    source: str | None


async def find_graduation_credits(
    session: AsyncSession, department_id: str, admission_year: int
) -> GraduationResult:
    department = await session.get(Department, department_id)
    if department is None:
        return GraduationResult(None, NO_RULE, None)
    rules = (
        await session.execute(
            select(GraduationRule).where(
                or_(
                    GraduationRule.department_id == department.id,
                    GraduationRule.college_id == department.college_id,
                )
            )
        )
    ).scalars()
    for rule in sorted(rules, key=lambda r: (r.department_id is None, r.priority)):
        if _in_range(admission_year, rule.admission_year_from, rule.admission_year_to):
            return GraduationResult(rule.credits, rule.reason, rule.source)
    return GraduationResult(None, NO_RULE, None)
