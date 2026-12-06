"""crawl/ 의 CSV 로 소속 정보와 학교 시설을 DB 에 채운다.

    crawl/departments.csv       단과대학, 학과 (파일 순서가 화면 순서)
    crawl/budget_rules.csv      마일리지 총량 규칙
    crawl/graduation_rules.csv  졸업 학점 규칙
    crawl/buildings.csv         건물
    crawl/anchors.csv           기준 위치 (정문, 동문 등)

실행 (apps/backend 에서, `alembic upgrade head` 다음)
    python -m libs.catalog.load

여러 번 돌려도 된다. 단과대학과 학과는 id 기준으로 덮어쓰고 CSV 에 없는 것은 지운다
(그 학과를 고른 학생이 있으면 멈춘다). 규칙, 건물, 기준 위치는 모두 지우고 다시 넣는다.
건물을 가리키는 강의실이 있으면 건물은 덮어쓰기만 한다.

CSV 는 이름을 쓰고 DB 는 고정 id 를 쓴다. 이름과 id 의 대응은 아래 COLLEGE_IDS, DEPARTMENT_IDS.
학과를 더하면 여기에 id 를 붙인다. 한 번 붙인 id 는 바꾸지 않는다 (학생 정보가 가리킨다).
"""

import csv
import sys
from pathlib import Path

from sqlalchemy import delete, func, select, update
from sqlalchemy.orm import Session

from libs.db.models import (
    Anchor,
    BudgetRule,
    Building,
    Classroom,
    College,
    Department,
    GraduationRule,
    OfferingUnit,
    Profile,
    ProfileMajor,
)
from libs.db.session import make_sync_engine

CRAWL = Path(__file__).resolve().parents[4] / "crawl"

COLLEGE_IDS = {
    "문과대학": "humanities",
    "상경대학": "commerce",
    "경영대학": "business",
    "이과대학": "science",
    "공과대학": "engineering",
    "생명시스템대학": "life",
    "인공지능융합대학": "ai",
    "신과대학": "theology",
    "사회과학대학": "social",
    "음악대학": "music",
    "생활과학대학": "human_ecology",
    "교육과학대학": "education",
    "약학대학": "pharmacy",
    "글로벌인재대학": "global_talent",
    "언더우드국제대학": "uic",
    "의과대학": "medicine",
    "치과대학": "dentistry",
    "간호대학": "nursing",
}

# (단과대학, 학과) → id
DEPARTMENT_IDS = {
    ("문과대학", "국어국문학"): "kor",
    ("문과대학", "중어중문학"): "cll",
    ("문과대학", "영어영문학"): "ell",
    ("문과대학", "독어독문학"): "ger",
    ("문과대학", "불어불문학"): "fre",
    ("문과대학", "노어노문학"): "rus",
    ("문과대학", "사학"): "his",
    ("문과대학", "철학"): "phi",
    ("문과대학", "문헌정보학"): "lis",
    ("문과대학", "심리학"): "psy",
    ("상경대학", "경제학부"): "eco",
    ("상경대학", "응용통계학"): "sta",
    ("경영대학", "경영학과"): "biz",
    ("이과대학", "수학"): "mat",
    ("이과대학", "물리학"): "phy",
    ("이과대학", "화학"): "che",
    ("이과대학", "지구시스템과학"): "ess",
    ("이과대학", "천문우주학"): "ast",
    ("이과대학", "대기과학"): "atm",
    ("공과대학", "화공생명공학과"): "daa",
    ("공과대학", "전기전자공학과"): "eee",
    ("공과대학", "건축공학과 건축공학전공"): "arc_eng",
    ("공과대학", "건축공학과 건축학전공(5년제)"): "arc_5yr",
    ("공과대학", "도시공학과"): "crp",
    ("공과대학", "건설환경공학과"): "cee",
    ("공과대학", "기계공학과"): "meu",
    ("공과대학", "신소재공학과"): "mst",
    ("공과대학", "산업공학과"): "iie",
    ("공과대학", "시스템반도체공학과"): "sys",
    ("공과대학", "디스플레이융합공학과"): "dit",
    ("생명시스템대학", "시스템생물학"): "bio",
    ("생명시스템대학", "생화학"): "bch",
    ("생명시스템대학", "생명공학"): "bte",
    ("인공지능융합대학", "첨단컴퓨팅학부"): "acs",
    ("인공지능융합대학", "컴퓨터과학과"): "cas",
    ("인공지능융합대학", "인공지능학과"): "aic",
    ("인공지능융합대학", "인공지능시스템학과"): "ais",
    ("인공지능융합대학", "첨단융합공학부"): "acf",
    ("인공지능융합대학", "IT융합공학전공"): "iit",
    ("인공지능융합대학", "지능형반도체전공"): "sct",
    ("인공지능융합대학", "모빌리티시스템전공"): "mbt",
    ("신과대학", "신학"): "the",
    ("사회과학대학", "정치외교학"): "pol",
    ("사회과학대학", "행정학"): "pub",
    ("사회과학대학", "사회복지학"): "sow",
    ("사회과학대학", "사회학"): "soc",
    ("사회과학대학", "문화인류학"): "ant",
    ("사회과학대학", "언론홍보영상학부"): "com",
    ("음악대학", "교회음악과"): "chm",
    ("음악대학", "성악과"): "vom",
    ("음악대학", "피아노과"): "pia",
    ("음악대학", "관현악과"): "orc",
    ("음악대학", "작곡과"): "cmp",
    ("생활과학대학", "의류환경학"): "cnt",
    ("생활과학대학", "식품영양학"): "fns",
    ("생활과학대학", "실내건축학"): "hid",
    ("생활과학대학", "아동.가족학"): "cfs",
    ("생활과학대학", "통합디자인학"): "dsn",
    ("교육과학대학", "교육학"): "edu",
    ("교육과학대학", "체육교육학"): "ped",
    ("교육과학대학", "스포츠응용산업학"): "sls",
    ("언더우드국제대학", "언더우드학부 비교문학과문화"): "uic_clc",
    ("언더우드국제대학", "언더우드학부 경제학"): "uic_eco",
    ("언더우드국제대학", "언더우드학부 국제학"): "uic_ism",
    ("언더우드국제대학", "언더우드학부 정치외교학"): "uic_pol",
    ("언더우드국제대학", "언더우드학부 생명과학공학"): "uic_lsb",
    ("언더우드국제대학", "융합인문사회과학부 아시아학"): "uic_asp",
    ("언더우드국제대학", "융합인문사회과학부 문화디자인경영"): "uic_cdm",
    ("언더우드국제대학", "융합인문사회과학부 정보인터랙션디자인"): "uic_iid",
    ("언더우드국제대학", "융합인문사회과학부 창의기술경영"): "uic_ctm",
    ("언더우드국제대학", "융합인문사회과학부 정의법리더십"): "uic_jcl",
    ("언더우드국제대학", "융합인문사회과학부 계량위험관리"): "uic_qrm",
    ("언더우드국제대학", "융합인문사회과학부 과학기술정책"): "uic_stp",
    ("언더우드국제대학", "융합인문사회과학부 지속개발협력"): "uic_sdc",
    ("언더우드국제대학", "융합과학공학부 나노과학공학"): "uic_nse",
    ("언더우드국제대학", "융합과학공학부 에너지환경융합"): "uic_ese",
    ("글로벌인재대학", "국제통상전공"): "gic",
    ("글로벌인재대학", "한국언어문화교육전공"): "gke",
    ("글로벌인재대학", "문화미디어전공"): "gcm",
    ("글로벌인재대학", "바이오생활공학전공"): "gbl",
    ("글로벌인재대학", "응용정보공학전공"): "gai",
    ("의과대학", "의예"): "med",
    ("치과대학", "치의예"): "den",
    ("간호대학", "간호학"): "nur",
    ("약학대학", "약학"): "phm",
}


def _rows(name: str) -> list[dict[str, str]]:
    with open(CRAWL / name, encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def _int(value: str) -> int | None:
    return int(value) if value.strip() else None


def _department_id(college: str, department: str) -> str:
    key = (college, department)
    if key not in DEPARTMENT_IDS:
        sys.exit(
            f"DEPARTMENT_IDS 에 {college} {department} 의 id 가 없어요. load.py 에 붙여 주세요."
        )
    return DEPARTMENT_IDS[key]


def _scope(row: dict[str, str]) -> dict[str, str | None]:
    """규칙 한 줄의 범위: 학과가 있으면 학과, 없으면 단과대학."""
    if row["department"]:
        return {
            "college_id": None,
            "department_id": _department_id(row["college"], row["department"]),
        }
    return {"college_id": COLLEGE_IDS[row["college"]], "department_id": None}


def load_catalog(session: Session) -> tuple[int, int]:
    departments = _rows("departments.csv")
    colleges = list(dict.fromkeys(r["college"] for r in departments))
    for sort, name in enumerate(colleges):
        session.merge(College(id=COLLEGE_IDS[name], name=name, sort=sort))
    session.flush()
    dept_ids = []
    for sort, r in enumerate(departments):
        did = _department_id(r["college"], r["department"])
        dept_ids.append(did)
        session.merge(
            Department(
                id=did, college_id=COLLEGE_IDS[r["college"]], name=r["department"], sort=sort
            )
        )
    session.flush()

    # CSV 에서 빠진 학과: 고른 학생이 있으면 멈추고, 없으면 지운다
    gone = select(Department.id).where(Department.id.not_in(dept_ids))
    used = session.scalars(
        select(Profile.department_id)
        .where(Profile.department_id.in_(gone))
        .union(select(ProfileMajor.department_id).where(ProfileMajor.department_id.in_(gone)))
    ).all()
    if used:
        sys.exit(f"CSV 에서 빠진 학과를 고른 학생이 있어요: {sorted(set(used))}")
    session.execute(delete(BudgetRule))
    session.execute(delete(GraduationRule))
    session.execute(
        update(OfferingUnit).where(OfferingUnit.department_id.in_(gone)).values(department_id=None)
    )
    session.execute(delete(Department).where(Department.id.not_in(dept_ids)))
    college_ids = [COLLEGE_IDS[c] for c in colleges]
    gone_colleges = select(College.id).where(College.id.not_in(college_ids))
    session.execute(
        update(OfferingUnit)
        .where(OfferingUnit.college_id.in_(gone_colleges))
        .values(college_id=None)
    )
    session.execute(delete(College).where(College.id.not_in(college_ids)))

    budget = _rows("budget_rules.csv")
    for r in budget:
        session.add(
            BudgetRule(
                **_scope(r),
                admission_year_from=_int(r["admission_year_from"]),
                grade_from=_int(r["grade_from"]),
                budget=int(r["budget"]),
            )
        )
    graduation = _rows("graduation_rules.csv")
    for r in graduation:
        session.add(
            GraduationRule(
                **_scope(r),
                admission_year_from=_int(r["admission_year_from"]),
                credits=int(r["credits"]),
            )
        )
    # 학과와 이어진 개설 단위의 단과대학을 학과의 단과대학으로 맞춘다
    for unit in session.scalars(
        select(OfferingUnit).where(OfferingUnit.department_id.is_not(None))
    ):
        unit.college_id = session.get(Department, unit.department_id).college_id
    return len(budget), len(graduation)


def load_campus(session: Session) -> tuple[int, int]:
    buildings = _rows("buildings.csv")
    if not session.scalar(select(func.count()).select_from(Classroom)):
        session.execute(delete(Building))
    for r in buildings:
        session.merge(
            Building(
                id=r["id"],
                name=r["name"],
                campus=r["campus"],
                latitude=float(r["latitude"]),
                longitude=float(r["longitude"]),
            )
        )
    anchors = _rows("anchors.csv")
    session.execute(delete(Anchor))
    campus_names = {"sc": "신촌", "kj": "국제"}
    for r in anchors:
        session.add(
            Anchor(
                campus=campus_names.get(r["campus"], r["campus"]),
                name=r["name"],
                latitude=float(r["latitude"]),
                longitude=float(r["longitude"]),
            )
        )
    return len(buildings), len(anchors)


def main() -> None:
    with Session(make_sync_engine()) as session, session.begin():
        budget, graduation = load_catalog(session)
        buildings, anchors = load_campus(session)
        colleges = session.scalar(select(func.count()).select_from(College))
        departments = session.scalar(select(func.count()).select_from(Department))
        linked = session.scalar(
            select(func.count())
            .select_from(OfferingUnit)
            .where(OfferingUnit.department_id.is_not(None))
        )
    print(
        f"단과대학 {colleges}, 학과 {departments}, 총량 규칙 {budget}, 졸업 학점 규칙 {graduation},"
        f" 건물 {buildings}, 기준 위치 {anchors}. 학과와 이어진 개설 단위 {linked}"
    )


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
