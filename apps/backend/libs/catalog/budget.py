"""학과, 학번, 학년으로 한 학기 마일리지 총량을 찾는다."""

from dataclasses import dataclass

from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from libs.db.models import BudgetRule, Department

NO_RULE = "수강편람 표에 이 소속의 기준이 없어요. 학과 사무실에 확인해 주세요."


@dataclass(frozen=True)
class BudgetResult:
    budget: int | None  # 맞는 규칙이 없으면 None
    reason: str
    source: str | None


def _in_range(value: int, start: int | None, end: int | None) -> bool:
    return (start is None or start <= value) and (end is None or value <= end)


async def find_budget(
    session: AsyncSession, department_id: str, admission_year: int, grade: int
) -> BudgetResult | None:
    """학과가 없으면 None. 학과는 있는데 맞는 규칙이 없으면 budget 이 None 인 결과."""
    department = await session.get(Department, department_id)
    if department is None:
        return None

    rules = (
        await session.execute(
            select(BudgetRule).where(
                or_(
                    BudgetRule.department_id == department.id,
                    BudgetRule.college_id == department.college_id,
                )
            )
        )
    ).scalars()
    # 학과 규칙 먼저, 그다음 priority 순
    ordered = sorted(rules, key=lambda r: (r.department_id is None, r.priority))
    for rule in ordered:
        year_ok = _in_range(admission_year, rule.admission_year_from, rule.admission_year_to)
        if year_ok and _in_range(grade, rule.grade_from, rule.grade_to):
            return BudgetResult(rule.budget, rule.reason, rule.source)
    return BudgetResult(None, NO_RULE, None)
