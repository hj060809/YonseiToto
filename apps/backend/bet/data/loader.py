"""data/mileage.db → 학기별 MileageDataset 목록.

표 구조는 schema.py 맨 위 설명 참고.
식별자(학정 번호, 학과, 이수구분, 개설대학)는 이미 vocabulary 번호(정수)라 그대로 꺼낸다.

사용
    from bet.data.loader import load, vocabulary
    datasets = load()           # 학기 번호 순
    names = vocabulary()        # {종류: {번호: 문자열}}, 화면 표시용
"""
import sqlite3
from collections import defaultdict
from pathlib import Path

from ..dataset import Bid, Course, MileageDataset

DB_PATH = Path(__file__).with_name("mileage.db")

BID_COLUMNS = ("course_code, division, grade, isInMajor, mileage, requested, isGraduate, isFirst, "
               "isRegistered, creditCompletionRate, earnedBefPerAllowed")


def load(path: Path = DB_PATH) -> list[MileageDataset]:
    """DB 전체를 학기별 MileageDataset 으로 읽는다. 학기 번호 순."""
    conn = sqlite3.connect(path)

    target_grades = defaultdict(list)       # (학정 번호, 분반) → 대상 학년 목록
    for c, d, g in conn.execute("SELECT course_code, division, grade FROM course_target_grades ORDER BY grade"):
        target_grades[(c, d)].append(g)
    grade_quotas = defaultdict(dict)        # (학기, 학정 번호, 분반) → {학년: 정원}
    for s, c, d, g, q in conn.execute("SELECT semester, course_code, division, grade, quota FROM course_grade_quotas"):
        grade_quotas[(s, c, d)][g] = q

    courses = defaultdict(list)
    for s, c, d, title, credits, cls, col, dept, capacity, max_mileage, major_quota in conn.execute(
            "SELECT s.semester, s.course_code, s.division, i.title, i.credits, i.classification, i.college, "
            "i.departure, s.capacity, s.maxMileage, s.majorQuotaPercent "
            "FROM courses s JOIN course_info i USING (course_code, division)"):
        courses[s].append(Course(
            course_code=c, division=d, title=title, credits=credits,
            targetGrade=tuple(target_grades[(c, d)]), classification=cls, college=col, departure=dept,
            capacity=capacity, maxMileage=max_mileage, majorQuotaPercent=major_quota,
            gradeQuotas=grade_quotas[(s, c, d)]))

    bids = defaultdict(list)
    for s, c, d, grade, major, mileage, requested, graduate, first, registered, completion, earned in conn.execute(
            f"SELECT semester, {BID_COLUMNS} FROM bids ORDER BY id"):
        bids[s].append(Bid(
            course_code=c, division=d, grade=grade, isInMajor=bool(major), mileage=mileage,
            requested=requested, isGraduate=bool(graduate), isFirst=bool(first), isRegistered=bool(registered),
            creditCompletionRate=completion, earnedBefPerAllowed=earned))

    semesters = [s for (s,) in conn.execute("SELECT semester FROM semesters ORDER BY semester")]
    conn.close()
    return [MileageDataset(semester=s, bids=bids[s], courses=courses[s]) for s in semesters]


def vocabulary(path: Path = DB_PATH) -> dict[str, dict[int, str]]:
    """번호 → 원래 문자열. {종류: {번호: 문자열}}. 종류: course_code, department, classification, college."""
    conn = sqlite3.connect(path)
    out = defaultdict(dict)
    for kind, i, name in conn.execute("SELECT kind, id, name FROM vocabulary"):
        out[kind][i] = name
    conn.close()
    return dict(out)
