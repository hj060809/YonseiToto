"""학과와 학번으로 졸업학점을 찾는다. 규칙 고르는 법은 budget.py 와 같다 (학년 없이)."""

from dataclasses import dataclass

from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from apps.client.catalog.budget import describe, pick, scope_name
from libs.database.models.catalog import Department, GraduationRule

NO_RULE = "대학요람에 이 소속의 졸업학점이 없어요."
SOURCE = "2026 연세대학교 대학요람"


@dataclass(frozen=True)
class GraduationResult:
    credits: int | None  # 요람에 없으면 None
    reason: str
    source: str | None


async def find_graduation_credits(
    session: AsyncSession, department_id: str, admission_year: int
) -> GraduationResult:
    department = await session.get(Department, department_id)
    if department is None:
        return GraduationResult(None, NO_RULE, None)
    rules = (
        (
            await session.execute(
                select(GraduationRule).where(
                    or_(
                        GraduationRule.department_id == department.id,
                        GraduationRule.college_id == department.college_id,
                    )
                )
            )
        )
        .scalars()
        .all()
    )
    rule = pick(rules, lambda r: (r.admission_year_from,), (admission_year,))
    if rule is None:
        return GraduationResult(None, NO_RULE, None)
    scope = await scope_name(session, rule, department)
    reason = describe(
        scope, rule.admission_year_from, None, f"졸업학점 {rule.credits}", rule.credits
    )
    return GraduationResult(rule.credits, reason, SOURCE)
