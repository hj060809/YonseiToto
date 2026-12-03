"""백엔드 DB → 학기별 MileageDataset 목록.

DB 는 백엔드와 같은 것을 쓴다. 연결 주소는 apps/backend/.env 의 DIRECT_URL 이고,
없으면 로컬 SQLite 파일(apps/backend/data/yonpick.db)이다. 표 구조는 apps/backend/libs/db/models/mileage.py 참고.
식별자(학정 번호, 학과, 이수구분, 개설대학)는 DB 의 번호(정수)를 그대로 꺼낸다.

사용
    from bet.data.loader import load, vocabulary
    datasets = load()           # 학기 번호 순
    names = vocabulary()        # {종류: {번호: 문자열}}, 화면 표시용
"""
import sys
from collections import defaultdict
from pathlib import Path

from sqlalchemy import Engine, select

# engine 은 bet 을 최상위 패키지로 import 한다 (저장한 모델 파일이 bet.* 경로를 기억하므로).
# 백엔드 코드(libs)는 apps/backend 에 있으므로 그 폴더를 경로에 넣는다.
BACKEND_DIR = Path(__file__).resolve().parents[3]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from libs.db.models import (  # noqa: E402
    Bid as BidRow,
    Classification,
    Course as CourseRow,
    CourseCode,
    CourseGradeQuota,
    CourseInfo,
    CourseTargetGrade,
    OfferingCollege,
    OfferingDepartment,
    Semester,
)
from libs.db.session import make_sync_engine  # noqa: E402

from ..dataset import Bid, Course, MileageDataset  # noqa: E402


def load(engine: Engine | None = None) -> list[MileageDataset]:
    """DB 전체를 학기별 MileageDataset 으로 읽는다. 학기 번호 순."""
    engine = engine or make_sync_engine()
    with engine.connect() as conn:
        target_grades = defaultdict(list)       # (학정 번호, 분반) → 대상 학년 목록
        for c, d, g in conn.execute(
                select(CourseTargetGrade.course_code_id, CourseTargetGrade.division, CourseTargetGrade.grade)
                .order_by(CourseTargetGrade.grade)):
            target_grades[(c, d)].append(g)
        grade_quotas = defaultdict(dict)        # (학기, 학정 번호, 분반) → {학년: 정원}
        for s, c, d, g, q in conn.execute(
                select(CourseGradeQuota.semester, CourseGradeQuota.course_code_id, CourseGradeQuota.division,
                       CourseGradeQuota.grade, CourseGradeQuota.quota)):
            grade_quotas[(s, c, d)][g] = q

        courses = defaultdict(list)
        for s, c, d, title, credits, cls, col, dept, capacity, max_mileage, major_quota in conn.execute(
                select(CourseRow.semester, CourseRow.course_code_id, CourseRow.division, CourseInfo.title,
                       CourseInfo.credits, CourseInfo.classification_id, CourseInfo.offering_college_id,
                       CourseInfo.offering_department_id, CourseRow.capacity, CourseRow.max_mileage,
                       CourseRow.major_quota_percent)
                .join(CourseInfo, (CourseInfo.course_code_id == CourseRow.course_code_id)
                      & (CourseInfo.division == CourseRow.division))
                .order_by(CourseRow.semester, CourseRow.course_code_id, CourseRow.division)):
            courses[s].append(Course(
                course_code=c, division=d, title=title, credits=credits,
                targetGrade=tuple(target_grades[(c, d)]), classification=cls, college=col, departure=dept,
                capacity=capacity, maxMileage=max_mileage, majorQuotaPercent=major_quota,
                gradeQuotas=grade_quotas[(s, c, d)]))

        bids = defaultdict(list)
        for s, c, d, grade, major, mileage, requested, graduate, first, registered, completion, earned in conn.execute(
                select(BidRow.semester, BidRow.course_code_id, BidRow.division, BidRow.grade, BidRow.is_in_major,
                       BidRow.mileage, BidRow.requested, BidRow.is_graduate, BidRow.is_first, BidRow.is_registered,
                       BidRow.credit_completion_rate, BidRow.earned_bef_per_allowed)
                .order_by(BidRow.id)):
            bids[s].append(Bid(
                course_code=c, division=d, grade=grade, isInMajor=bool(major), mileage=mileage,
                requested=requested, isGraduate=bool(graduate), isFirst=bool(first), isRegistered=bool(registered),
                creditCompletionRate=completion, earnedBefPerAllowed=earned))

        semesters = list(conn.execute(select(Semester.semester).order_by(Semester.semester)).scalars())
    return [MileageDataset(semester=s, bids=bids[s], courses=courses[s]) for s in semesters]


# 종류 → (표, 문자열 열). 종류 이름은 저장한 모델과 화면 코드가 쓰던 이름 그대로다
_VOCABULARY = {
    "course_code": (CourseCode, CourseCode.code),
    "department": (OfferingDepartment, OfferingDepartment.code),
    "classification": (Classification, Classification.name),
    "college": (OfferingCollege, OfferingCollege.code),
}


def vocabulary(engine: Engine | None = None) -> dict[str, dict[int, str]]:
    """번호 → 원래 문자열. {종류: {번호: 문자열}}. 종류: course_code, department, classification, college."""
    engine = engine or make_sync_engine()
    with engine.connect() as conn:
        return {kind: dict(conn.execute(select(model.id, column)).tuples().all())
                for kind, (model, column) in _VOCABULARY.items()}
