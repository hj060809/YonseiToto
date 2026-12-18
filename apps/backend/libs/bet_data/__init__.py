"""DB → 학기별 bet.MileageDataset 목록 (bet 모델의 학습·예측 입력).

연결 주소는 DIRECT_URL (없으면 로컬 SQLite data/yonpick.db).
식별자(과목, 개설 단위, 이수구분, 개설 대학)는 DB 의 번호(정수)를 그대로 쓴다.
실습 분반은 넘기지 않는다 (분반 번호만 쓴다).
정원이나 마일리지 상한이 NULL 인 분반 (공식 마일리지 결과가 없는 분반) 과
그 신청 기록은 읽지 않는다.
"""

from collections import defaultdict

from bet.dataset import Bid, Course, MileageDataset
from sqlalchemy import Engine, select

from libs.database import make_sync_engine
from libs.database.models.catalog import (
    College,
    CourseGradeQuota,
    CourseOffering,
    CourseProfessor,
    CourseTargetGrade,
    CourseTime,
    OfferingUnit,
    Semester,
)
from libs.database.models.catalog import Course as CourseRow
from libs.database.models.mileage import Bid as BidRow

# 정원·상한이 있는 분반만
_HAS_MILEAGE = (CourseRow.capacity.is_not(None), CourseRow.max_mileage.is_not(None))


def load(engine: Engine | None = None) -> list[MileageDataset]:
    """DB 전체를 학기별 MileageDataset 으로 읽는다. 학기 번호 순."""
    engine = engine or make_sync_engine()
    with engine.connect() as conn:
        # 단과대학 id → bet 의 college 번호 (colleges.sort + 1). 단과대학이 없는 개설 단위는 0
        colleges = {cid: sort + 1 for cid, sort in conn.execute(select(College.id, College.sort))}
        unit_college = {
            uid: colleges.get(cid, 0)
            for uid, cid in conn.execute(select(OfferingUnit.id, OfferingUnit.college_id))
        }
        target_grades = defaultdict(list)  # 분반 번호 → 대상 학년 목록
        for c, g in conn.execute(
            select(CourseTargetGrade.course_id, CourseTargetGrade.grade).order_by(
                CourseTargetGrade.grade
            )
        ):
            target_grades[c].append(g)
        grade_quotas = defaultdict(dict)  # 분반 번호 → {학년: 정원}
        for k, g, q in conn.execute(
            select(CourseGradeQuota.course_id, CourseGradeQuota.grade, CourseGradeQuota.quota)
        ):
            grade_quotas[k][g] = q
        offerings = defaultdict(list)  # 분반 번호 → [(개설 학과, 이수구분)], 대표가 먼저
        for k, unit, cls in conn.execute(
            select(
                CourseOffering.course_id,
                CourseOffering.offering_unit_id,
                CourseOffering.classification_id,
            ).order_by(
                CourseOffering.course_id, CourseOffering.sort, CourseOffering.offering_unit_id
            )
        ):
            offerings[k].append((unit, cls))
        professors = defaultdict(list)  # 분반 번호 → 교수 번호들
        for k, p in conn.execute(
            select(CourseProfessor.course_id, CourseProfessor.professor_id).order_by(
                CourseProfessor.course_id, CourseProfessor.professor_id
            )
        ):
            professors[k].append(p)
        times = defaultdict(set)  # 분반 번호 → {(요일, 교시)}
        for k, day, period in conn.execute(
            select(CourseTime.course_id, CourseTime.day, CourseTime.period)
        ):
            times[k].add((day, period))

        courses = defaultdict(list)
        for k, s, c, d, title, credits, capacity, max_mileage, major_quota in conn.execute(
            select(
                CourseRow.id,
                CourseRow.semester,
                CourseRow.course_code_id,
                CourseRow.division,
                CourseRow.title,
                CourseRow.credits,
                CourseRow.capacity,
                CourseRow.max_mileage,
                CourseRow.major_quota,
            )
            .where(*_HAS_MILEAGE)
            .order_by(
                CourseRow.semester,
                CourseRow.course_code_id,
                CourseRow.division,
                CourseRow.practice_division,
            )
        ):
            unit, cls = offerings[k][0]  # 대표 (sort 0)
            courses[s].append(
                Course(
                    course_code=c,
                    division=d,
                    title=title,
                    credits=credits,
                    targetGrade=tuple(target_grades[k]),
                    classification=cls,
                    college=unit_college.get(unit, 0),
                    departure=unit,
                    capacity=capacity,
                    maxMileage=max_mileage,
                    majorQuota=major_quota,
                    gradeQuotas=grade_quotas[k],
                    departures=tuple(u for u, _ in offerings[k]),
                    professors=tuple(professors.get(k, ())),
                    times=tuple(sorted(times.get(k, ()))),
                )
            )

        bids = defaultdict(list)
        for row in conn.execute(
            select(
                CourseRow.semester,
                CourseRow.course_code_id,
                CourseRow.division,
                BidRow.grade,
                BidRow.is_in_major,
                BidRow.mileage,
                BidRow.requested,
                BidRow.is_graduate,
                BidRow.is_first,
                BidRow.is_registered,
                BidRow.credit_completion_rate,
                BidRow.earned_bef_per_allowed,
            )
            .join(CourseRow, CourseRow.id == BidRow.course_id)
            .where(*_HAS_MILEAGE)
            .order_by(BidRow.id)
        ):
            bids[row.semester].append(
                Bid(
                    course_code=row.course_code_id,
                    division=row.division,
                    grade=row.grade,
                    isInMajor=bool(row.is_in_major),
                    mileage=row.mileage,
                    requested=row.requested,
                    isGraduate=bool(row.is_graduate),
                    isFirst=bool(row.is_first),
                    isRegistered=bool(row.is_registered),
                    creditCompletionRate=row.credit_completion_rate,
                    earnedBefPerAllowed=row.earned_bef_per_allowed,
                )
            )

        semesters = conn.execute(select(Semester.semester).order_by(Semester.semester)).scalars()
        return [MileageDataset(semester=s, bids=bids[s], courses=courses[s]) for s in semesters]
