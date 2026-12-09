"""백엔드 DB → 학기별 MileageDataset 목록.

DB 는 백엔드와 같은 것을 쓴다. 연결 주소는 apps/backend/.env 의 DIRECT_URL 이고,
없으면 로컬 SQLite 파일(crawl/data/yonpick.db)이다. 표 구조는 apps/backend/libs/db/models/mileage.py 참고.
식별자(과목, 개설 단위, 이수구분, 개설 대학)는 DB 의 번호(정수)를 그대로 꺼낸다.
실습 분반은 아직 engine 에 넘기지 않는다 (분반 번호만 쓴다).
정원이나 마일리지 상한이 NULL 인 분반 (공식 마일리지 결과가 없는 분반) 과
그 신청 기록은 읽지 않는다.

사용
    from bet.data.loader import load, vocabulary
    datasets = load()           # 학기 번호 순
    names = vocabulary()        # {종류: {번호: 문자열}}, 화면 표시용
"""
import sys
from collections import defaultdict
from pathlib import Path

from sqlalchemy import Engine, select, text
from sqlalchemy.exc import SQLAlchemyError

# engine 은 bet 을 최상위 패키지로 import 한다 (저장한 모델 파일이 bet.* 경로를 기억하므로).
# 백엔드 코드(libs)는 apps/backend 에 있으므로 그 폴더를 경로에 넣는다.
BACKEND_DIR = Path(__file__).resolve().parents[3]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from libs.db.models import (  # noqa: E402
    Bid as BidRow,
    Classification,
    College,
    Course as CourseRow,
    CourseCode,
    CourseGradeQuota,
    CourseOffering,
    CourseTargetGrade,
    OfferingUnit,
    Semester,
)
from libs.db.session import make_sync_engine  # noqa: E402

from ..dataset import Bid, Course, MileageDataset  # noqa: E402


def _college_numbers(conn) -> dict[str, int]:
    """단과대학 id → engine 의 college 번호 (colleges.sort + 1). 단과대학이 없는 개설 단위는 0."""
    return {cid: sort + 1 for cid, sort in conn.execute(select(College.id, College.sort))}


def _professors(conn) -> dict[int, tuple[int, ...]]:
    """학기별 과목 번호 → 담당 교수 번호들. course_professor 표가 없는 DB(예: 옛 SQLite)면 빈 dict."""
    out = defaultdict(list)
    try:
        with conn.begin_nested():
            for k, p in conn.execute(text("SELECT course_id, professor_id FROM course_professor "
                                          "ORDER BY course_id, professor_id")):
                out[k].append(p)
    except SQLAlchemyError:
        return {}
    return {k: tuple(v) for k, v in out.items()}


def _times(conn) -> dict[int, tuple[tuple[int, int], ...]]:
    """학기별 과목 번호 → 강의 시간 ((요일, 교시), ...). course_times 표가 없는 DB 면 빈 dict."""
    out = defaultdict(set)
    try:
        with conn.begin_nested():
            for k, day, period in conn.execute(text("SELECT course_id, day, period FROM course_times")):
                out[k].add((day, period))
    except SQLAlchemyError:
        return {}
    return {k: tuple(sorted(v)) for k, v in out.items()}


def load(engine: Engine | None = None) -> list[MileageDataset]:
    """DB 전체를 학기별 MileageDataset 으로 읽는다. 학기 번호 순."""
    engine = engine or make_sync_engine()
    with engine.connect() as conn:
        colleges = _college_numbers(conn)
        unit_college = {uid: colleges.get(cid, 0) for uid, cid in conn.execute(
            select(OfferingUnit.id, OfferingUnit.college_id))}
        target_grades = defaultdict(list)       # 학기별 과목 번호 → 대상 학년 목록
        for c, g in conn.execute(
                select(CourseTargetGrade.course_id, CourseTargetGrade.grade).order_by(CourseTargetGrade.grade)):
            target_grades[c].append(g)
        grade_quotas = defaultdict(dict)        # 분반 번호 → {학년: 정원}
        for k, g, q in conn.execute(select(CourseGradeQuota.course_id, CourseGradeQuota.grade, CourseGradeQuota.quota)):
            grade_quotas[k][g] = q

        offerings = defaultdict(list)           # 학기별 과목 번호 → [(개설 학과, 이수구분)], 대표가 먼저
        for k, unit, cls in conn.execute(
                select(CourseOffering.course_id, CourseOffering.offering_unit_id,
                       CourseOffering.classification_id)
                .order_by(CourseOffering.course_id, CourseOffering.sort, CourseOffering.offering_unit_id)):
            offerings[k].append((unit, cls))

        professors = _professors(conn)
        times = _times(conn)

        courses = defaultdict(list)
        for k, s, c, d, title, credits, capacity, max_mileage, major_quota in conn.execute(
                select(CourseRow.id, CourseRow.semester, CourseRow.course_code_id, CourseRow.division,
                       CourseRow.title, CourseRow.credits, CourseRow.capacity, CourseRow.max_mileage,
                       CourseRow.major_quota)
                .where(CourseRow.capacity.is_not(None), CourseRow.max_mileage.is_not(None))
                .order_by(CourseRow.semester, CourseRow.course_code_id, CourseRow.division,
                          CourseRow.practice_division)):
            unit, cls = offerings[k][0]          # 대표 (sort 0)
            courses[s].append(Course(
                course_code=c, division=d, title=title, credits=credits,
                targetGrade=tuple(target_grades[k]), classification=cls, college=unit_college.get(unit, 0),
                departure=unit, capacity=capacity, maxMileage=max_mileage, majorQuota=major_quota,
                gradeQuotas=grade_quotas[k], departures=tuple(u for u, _ in offerings[k]),
                professors=professors.get(k, ()), times=times.get(k, ())))

        bids = defaultdict(list)
        for s, c, d, grade, major, mileage, requested, graduate, first, registered, completion, earned in conn.execute(
                select(CourseRow.semester, CourseRow.course_code_id, CourseRow.division, BidRow.grade,
                       BidRow.is_in_major, BidRow.mileage, BidRow.requested, BidRow.is_graduate, BidRow.is_first,
                       BidRow.is_registered, BidRow.credit_completion_rate, BidRow.earned_bef_per_allowed)
                .join(CourseRow, CourseRow.id == BidRow.course_id)
                .where(CourseRow.capacity.is_not(None), CourseRow.max_mileage.is_not(None))
                .order_by(BidRow.id)):
            bids[s].append(Bid(
                course_code=c, division=d, grade=grade, isInMajor=bool(major), mileage=mileage,
                requested=requested, isGraduate=bool(graduate), isFirst=bool(first), isRegistered=bool(registered),
                creditCompletionRate=completion, earnedBefPerAllowed=earned))

        semesters = list(conn.execute(select(Semester.semester).order_by(Semester.semester)).scalars())
    return [MileageDataset(semester=s, bids=bids[s], courses=courses[s]) for s in semesters]


# 종류 → 번호와 문자열을 꺼내는 select. 종류 이름은 저장한 모델과 화면 코드가 쓰던 이름 그대로다
_VOCABULARY = {
    "course_code": select(CourseCode.id, CourseCode.code),
    "department": select(OfferingUnit.id, OfferingUnit.name),
    "classification": select(Classification.id, Classification.name),
    "college": select(College.sort + 1, College.name),
}


def vocabulary(engine: Engine | None = None) -> dict[str, dict[int, str]]:
    """번호 → 원래 문자열. {종류: {번호: 문자열}}. 종류: course_code, department, classification, college."""
    engine = engine or make_sync_engine()
    with engine.connect() as conn:
        return {kind: dict(conn.execute(statement).tuples().all()) for kind, statement in _VOCABULARY.items()}
