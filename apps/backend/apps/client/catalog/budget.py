"""학과, 학번, 학년으로 한 학기 마일리지 총량을 찾는다.

규칙 고르는 법 (libs/database/models/catalog.py BudgetRule)
    학과 규칙이 있으면 학과 규칙, 없으면 단과대학 규칙 중에서
    입학 연도와 학년이 '시작' 이상인 줄을 남기고 (admission_year_from, grade_from) 이 가장 큰 줄.
    비어 있는 시작은 '처음부터'.
"""

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import TypeVar

from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from libs.database.models.catalog import BudgetRule, College, Department

NO_RULE = "수강편람 표에 이 소속의 기준이 없어요. 학과 사무실에 확인해 주세요."
SOURCE = "2026학년도 2학기 수강편람"

R = TypeVar("R")


@dataclass(frozen=True)
class BudgetResult:
    budget: int | None  # 맞는 규칙이 없으면 None
    reason: str
    source: str | None


def _start(value: int | None) -> int:
    return -1 if value is None else value


def pick(
    rules: Sequence[R], key: Callable[[R], tuple[int | None, ...]], values: tuple[int, ...]
) -> R | None:
    """학과 규칙 먼저, 없으면 단과대학 규칙.
    그 안에서 시작이 모두 값 이하인 줄 중 시작이 가장 큰 줄.

    rules 의 각 줄은 department_id 를 가진다. key 는 그 줄의 시작들(입학 연도, 학년 등).
    """
    for level in (
        [r for r in rules if r.department_id is not None],  # type: ignore[attr-defined]
        [r for r in rules if r.department_id is None],  # type: ignore[attr-defined]
    ):
        fit = [r for r in level if all(_start(s) <= v for s, v in zip(key(r), values, strict=True))]
        if fit:
            return max(fit, key=lambda r: tuple(_start(s) for s in key(r)))
    return None


def _topic(word: str) -> str:
    """받침이 있으면 '은', 없으면 '는'."""
    last = word[-1]
    has_final = "가" <= last <= "힣" and (ord(last) - ord("가")) % 28 != 0
    return "은" if has_final else "는"


def _copula(number: int) -> str:
    """숫자를 읽었을 때 받침이 있으면 '이에요', 없으면 '예요'. 예: 72예요, 76이에요, 130이에요."""
    return "예요" if str(number)[-1] in "2459" else "이에요"


def describe(
    scope: str, admission_year_from: int | None, grade_from: int | None, value: str, number: int
) -> str:
    """규칙 한 줄을 문장으로. 예: '공과대학 2022학번부터 3학년 이상은 72예요.'"""
    parts = [scope]
    if admission_year_from is not None:
        parts.append(f"{admission_year_from}학번부터")
    if grade_from is not None and grade_from > 1:
        parts.append(f"{grade_from}학년 이상")
    subject = " ".join(parts)
    return f"{subject}{_topic(subject)} {value}{_copula(number)}."


async def scope_name(session: AsyncSession, rule: object, department: Department) -> str:
    if getattr(rule, "department_id", None) is not None:
        return department.name
    college = await session.get(College, department.college_id)
    return college.name if college else department.college_id


async def find_budget(
    session: AsyncSession, department_id: str, admission_year: int, grade: int
) -> BudgetResult | None:
    """학과가 없으면 None. 학과는 있는데 맞는 규칙이 없으면 budget 이 None 인 결과."""
    department = await session.get(Department, department_id)
    if department is None:
        return None

    rules = (
        (
            await session.execute(
                select(BudgetRule).where(
                    or_(
                        BudgetRule.department_id == department.id,
                        BudgetRule.college_id == department.college_id,
                    )
                )
            )
        )
        .scalars()
        .all()
    )
    rule = pick(rules, lambda r: (r.admission_year_from, r.grade_from), (admission_year, grade))
    if rule is None:
        return BudgetResult(None, NO_RULE, None)
    scope = await scope_name(session, rule, department)
    reason = describe(
        scope, rule.admission_year_from, rule.grade_from, str(rule.budget), rule.budget
    )
    return BudgetResult(rule.budget, reason, SOURCE)
