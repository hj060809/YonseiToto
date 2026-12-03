"""libs/catalog/seed.py 의 단과대학, 학과, 마일리지 총량 규칙을 DB 에 채운다.

실행 (apps/backend 에서, `alembic upgrade head` 다음)
    python -m libs.catalog.load

여러 번 돌려도 된다. 단과대학과 학과는 id 기준으로 덮어쓰고 seed 에 없는 것은 지운다.
총량 규칙은 모두 지우고 다시 넣는다. 학생 학과와 과목 학과 코드(offering_departments)도 다시 잇는다.
"""

from sqlalchemy import delete, select, update
from sqlalchemy.orm import Session

from libs.catalog import seed
from libs.db.models import BudgetRule, College, Department, GraduationRule, OfferingDepartment
from libs.db.session import make_sync_engine


def link_offering_departments(session: Session) -> tuple[int, int]:
    """seed 의 engine_code 로 offering_departments.department_id 를 채운다.

    돌려주는 값: (이은 수, 과목 데이터에 없는 코드 수)
    """
    existing = set(session.execute(select(Department.id)).scalars())
    by_code = {
        code: dept_id for dept_id, _, _, code, _ in seed.DEPARTMENTS if code and dept_id in existing
    }
    session.execute(update(OfferingDepartment).values(department_id=None))
    rows = session.execute(
        select(OfferingDepartment).where(OfferingDepartment.code.in_(by_code))
    ).scalars()
    linked = 0
    for row in rows:
        row.department_id = by_code[row.code]
        linked += 1
    return linked, len(by_code) - linked


def load(session: Session) -> None:
    college_ids = [c for c, _ in seed.COLLEGES]
    dept_ids = [d for d, *_ in seed.DEPARTMENTS]

    session.execute(delete(BudgetRule))
    session.execute(delete(GraduationRule))
    for sort, (cid, name) in enumerate(seed.COLLEGES):
        session.merge(College(id=cid, name=name, sort=sort))
    session.flush()
    for sort, (did, cid, name, _code, note) in enumerate(seed.DEPARTMENTS):
        session.merge(Department(id=did, college_id=cid, name=name, sort=sort, note=note))
    session.flush()
    session.execute(delete(Department).where(Department.id.not_in(dept_ids)))
    session.execute(delete(College).where(College.id.not_in(college_ids)))

    for priority, (cid, did, y0, y1, g0, g1, budget, reason) in enumerate(seed.BUDGET_RULES):
        session.add(
            BudgetRule(
                college_id=cid,
                department_id=did,
                admission_year_from=y0,
                admission_year_to=y1,
                grade_from=g0,
                grade_to=g1,
                budget=budget,
                reason=reason,
                source=seed.SOURCE,
                priority=priority,
            )
        )

    for priority, (cid, did, y0, y1, credits, reason) in enumerate(seed.GRADUATION_RULES):
        session.add(
            GraduationRule(
                college_id=cid,
                department_id=did,
                admission_year_from=y0,
                admission_year_to=y1,
                credits=credits,
                reason=reason,
                source=seed.SOURCE,
                priority=priority,
            )
        )


def main() -> None:
    with Session(make_sync_engine()) as session, session.begin():
        load(session)
        linked, missing = link_offering_departments(session)
    print(
        f"단과대학 {len(seed.COLLEGES)}, 학과 {len(seed.DEPARTMENTS)},"
        f" 총량 규칙 {len(seed.BUDGET_RULES)}, 졸업학점 규칙 {len(seed.GRADUATION_RULES)}."
        f" 학과 코드 연결 {linked}, 과목 데이터에 없는 코드 {missing}"
    )


if __name__ == "__main__":
    main()
