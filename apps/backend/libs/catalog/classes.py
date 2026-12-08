"""crawl/ 의 수업시간표 CSV 로 분반 정보를 DB 에 채운다.

    crawl/classes.csv, class_times.csv, class_grade_quotas.csv, class_offerings.csv, bids.csv
        crawl/course/crawl.py 가 만든다 (raw/ 의 공식 수업시간표 응답에서)
    crawl/classrooms.csv   강의실 문자열 → 건물·호수. crawl/buildings/classrooms.py 가 만든다

실행 (apps/backend 에서, `python -m libs.catalog.load` 다음. 건물이 있어야 강의실을 넣는다)
    python -m libs.catalog.classes

분반 = (학기, 학정 번호, 분반, 실습 분반). CSV 한 줄이 DB 분반 하나다.
    예전 레포 데이터에는 실습 분반 번호가 없어 DB 에 0 으로 들어 있다.
    편람에 그 분반의 실습 분반 0 이 없으면, DB 의 실습 분반 0 을
    편람의 (폐강이 아닌) 가장 작은 실습 분반 번호로 바꾼다. 레포 신청 기록은 그 분반에 남는다.
편람 수업 시간에 음수 교시가 있는 분반 (예: '금-1,0,14') 은 넣지 않는다.
    DB 에 있으면 그 분반과 신청 기록, 학년 정원, 개설 목록, 대상 학년, 교수, 수업 시간을 지운다.
폐강 분반 (CSV 의 closed = 1) 도 다른 분반처럼 넣고 courses.closed 에 폐강 표시를 한다.
    폐강 분반은 시간표 후보와 과목 목록에서 뺀다 (libs/plan).
DB 에 이미 있는 분반
    과목명, 학점, 대상 학년, 교수, 수업 시간·강의실을 CSV 값으로 바꾼다.
    정원, 마일리지 상한, 전공자 정원, 신청 기록은 그대로 둔다.
DB 에 없는 분반
    편람의 모든 분반을 넣는다. 정원·상한이 비거나 0 이면 (마일리지 결과를 받지 않았거나 빈 응답)
    정원, 마일리지 상한, 전공자 정원을 NULL 로 둔다. 있으면 학년 정원과 신청 기록도 넣는다.
    학기, 학정 번호, 이수구분, 개설 단위가 없으면 만든다.
개설 목록 (course_offerings) 은 class_offerings.csv 의 교차 개설 목록을 모두 넣는다.
    이미 있는 개설 단위의 이수구분이 공식 값과 다르면 (레포 값) 공식 값으로 바꾼다.
    공식 목록에 없는 개설 단위 (레포에서 온 것) 는 지운다.
교수 칸은 '지창구,도지환' 처럼 여러 명이면 쉼표로 나눠 course_professor 에 한 명씩 넣는다.

여러 번 돌려도 된다. 수업 시간은 지우고 다시 넣고, 신청 기록은 그 분반에 하나도 없을 때만 넣는다.
온라인 수업은 건물 없는 온라인 강의실에 잇는다. 그중 OVERLAP_ROOMS 는 겹쳐도 되는 강의실로 표시한다.
강의실 문자열이 건물에 이어지지 않으면 (스포츠 시설, T.B.A. 등) 수업 시간의 강의실을 비운다.
개설 단위는 이름이 개설학과 코드(예: 0301)이거나 개설학과 이름인 것을 찾고,
없으면 코드를 이름으로 해서 만든다.
"""

import csv
import re
import sys
from collections import defaultdict
from pathlib import Path

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from libs.db.models import (
    Bid,
    Building,
    Classification,
    Classroom,
    Course,
    CourseCode,
    CourseGradeQuota,
    CourseOffering,
    CourseProfessor,
    CourseTargetGrade,
    CourseTime,
    OfferingUnit,
    Professor,
    Semester,
)
from libs.db.session import make_sync_engine

CRAWL = Path(__file__).resolve().parents[4] / "crawl"
# 다른 수업과 겹쳐도 수강신청이 되는 온라인 표기 (학교 규칙).
# 동영상(중복수강불가)·실시간온라인은 안 된다
OVERLAP_ROOMS = {"동영상콘텐츠", "동영상(중복수강가능)"}

Key = tuple[int, str, int, int]  # (학기, 학정 번호, 분반, 실습 분반)


def _rows(name: str) -> list[dict[str, str]]:
    path = CRAWL / name
    if not path.exists():
        return []
    with open(path, encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def _key(row: dict[str, str]) -> Key:
    return (
        int(row["semester"]),
        row["code"],
        int(row["division"]),
        int(row["practice_division"]),
    )


def _grouped(name: str) -> dict[Key, list[dict[str, str]]]:
    out = defaultdict(list)
    for r in _rows(name):
        out[_key(r)].append(r)
    return out


class _Lookup:
    """이름으로 찾고, 없으면 만드는 표들."""

    def __init__(self, session: Session) -> None:
        self.s = session
        self.professors = {p.name: p.id for p in session.scalars(select(Professor))}
        self.codes = {c.code: c.id for c in session.scalars(select(CourseCode))}
        self.classifications = {c.name: c.id for c in session.scalars(select(Classification))}
        self.units = {u.name: u.id for u in session.scalars(select(OfferingUnit))}
        self.semesters = set(session.scalars(select(Semester.semester)))

    def professors_of(self, names: str) -> list[int]:
        """'지창구,도지환' → 교수 번호들 (없으면 만든다)."""
        out = []
        for name in (n.strip() for n in names.split(",")):
            if not name:
                continue
            if name not in self.professors:
                p = Professor(name=name)
                self.s.add(p)
                self.s.flush()
                self.professors[name] = p.id
            if self.professors[name] not in out:
                out.append(self.professors[name])
        return out

    def semester(self, semester: int) -> None:
        if semester not in self.semesters:
            year, term = (semester + 1) // 2, 1 if semester % 2 else 2
            self.s.add(Semester(semester=semester, year=year, term=term))
            self.s.flush()
            self.semesters.add(semester)

    def code(self, code: str) -> int:
        if code not in self.codes:
            c = CourseCode(code=code)
            self.s.add(c)
            self.s.flush()
            self.codes[code] = c.id
        return self.codes[code]

    def classification(self, name: str) -> int:
        if name not in self.classifications:
            new_id = (max(self.classifications.values(), default=0)) + 1
            self.s.add(Classification(id=new_id, name=name))
            self.s.flush()
            self.classifications[name] = new_id
        return self.classifications[name]

    def unit(self, code: str, name: str) -> int:
        for candidate in (code, name):
            if candidate and candidate in self.units:
                return self.units[candidate]
        u = OfferingUnit(name=code or name)
        self.s.add(u)
        self.s.flush()
        self.units[u.name] = u.id
        return u.id


def load_classrooms(session: Session) -> dict[str, int]:
    """강의실 문자열 → classrooms.id. 건물이 DB 에 있는 것과 온라인 강의실 (건물이 빈 줄) 만."""
    buildings = set(session.scalars(select(Building.id)))
    found = {(c.building_id, c.room): c for c in session.scalars(select(Classroom))}
    for c in found.values():
        c.allows_overlap = c.building_id is None and c.room in OVERLAP_ROOMS
    existing = {k: c.id for k, c in found.items()}
    out = {}
    for r in _rows("classrooms.csv"):
        building = r["building_id"] or None
        if building is not None and building not in buildings:
            continue
        k = (building, r["room"])
        if k not in existing:
            c = Classroom(
                building_id=building,
                room=r["room"],
                name=r["name"],
                allows_overlap=building is None and r["room"] in OVERLAP_ROOMS,
            )
            session.add(c)
            session.flush()
            existing[k] = c.id
        out[r["text"]] = existing[k]
    return out


def _int_or_none(value: str) -> int | None:
    """빈 칸이나 0 은 NULL (마일리지 결과가 없는 분반)."""
    number = int(value or 0)
    return number or None


CHUNK = 1000  # IN (...) 하나에 넣는 번호 수
NEGATIVE_PERIOD = re.compile(r"-\d")  # 편람 수업 시간의 음수 교시 (예: '금-1,0,14')


def _delete_rows(session: Session, tables, ids: list[int]) -> None:
    """tables 에서 course_id 가 ids 인 줄을 지운다. 줄마다 묻지 않고 묶어서 지운다."""
    for i in range(0, len(ids), CHUNK):
        part = ids[i : i + CHUNK]
        for table in tables:
            session.execute(delete(table).where(table.course_id.in_(part)))


def _sync_offerings(
    session: Session,
    look: "_Lookup",
    target: Course,
    listed: list[dict[str, str]],
    existing: dict[int, dict[int, CourseOffering]],
    counts: dict[str, int],
) -> None:
    """개설 목록을 공식 목록 (listed: 그 분반이 나온 목록 줄들) 과 같게 맞춘다.

    없는 개설 단위는 더하고, 이수구분이 다르면 (레포 값) 공식 값으로 바꾸고,
    공식 목록에 없는 개설 단위 (레포에서 온 것) 는 지운다. 대표 (sort 0) 는 남은 것 중 앞 순서.
    새 과목은 CSV 줄의 단위가 대표.
    """
    have = existing[target.id]
    official: set[int] = set()
    for o in listed:
        unit = look.unit(o["offering_unit_code"], o["offering_unit"])
        official.add(unit)
        classification = look.classification(o["classification"])
        if unit in have:
            if have[unit].classification_id != classification:
                have[unit].classification_id = classification
                counts["fixed_classifications"] += 1
            continue
        row = CourseOffering(
            course_id=target.id,
            offering_unit_id=unit,
            classification_id=classification,
            sort=len(have),
        )
        session.add(row)
        have[unit] = row
        counts["new_offerings"] += 1
    for unit in [u for u in have if u not in official]:
        session.delete(have.pop(unit))
        counts["removed_offerings"] += 1
    for i, row in enumerate(sorted(have.values(), key=lambda x: x.sort)):
        row.sort = i


def load_classes(session: Session) -> dict[str, int]:
    look = _Lookup(session)
    rooms = load_classrooms(session)
    times = _grouped("class_times.csv")
    quotas = _grouped("class_grade_quotas.csv")
    listings = _grouped("class_offerings.csv")  # 교차 개설 목록 (개설 단위마다 한 줄)
    existing_offerings: dict[int, dict[int, CourseOffering]] = defaultdict(dict)
    for o in session.scalars(select(CourseOffering)):
        existing_offerings[o.course_id][o.offering_unit_id] = o
    bids = _grouped("bids.csv")
    db_courses: dict[Key, Course] = {
        (c.semester, code, c.division, c.practice_division): c
        for c, code in session.execute(
            select(Course, CourseCode.code).join(CourseCode, CourseCode.id == Course.course_code_id)
        )
    }
    rows = {_key(r): r for r in _rows("classes.csv")}
    counts = defaultdict(int)

    # 편람 수업 시간에 음수 교시가 있는 분반은 빼고, DB 에 있으면 지운다
    odd = {k for k, r in rows.items() if NEGATIVE_PERIOD.search(r["times"])}
    gone = [db_courses.pop(k).id for k in odd if k in db_courses]
    tables = (Bid, CourseGradeQuota, CourseOffering, CourseTargetGrade, CourseProfessor, CourseTime)
    _delete_rows(session, tables, gone)
    for i in range(0, len(gone), CHUNK):
        session.execute(delete(Course).where(Course.id.in_(gone[i : i + CHUNK])))
    for k in odd:
        del rows[k]
    counts["odd_times_deleted"] = len(gone)
    counts["odd_times_skipped"] = len(odd) - len(gone)

    # 레포 분반 (실습 분반 0) 의 번호를 편람의 가장 작은 실습 분반 번호로 바꾼다
    alive: dict[tuple[int, str, int], list[int]] = defaultdict(list)
    for k, r in rows.items():
        if r["closed"] != "1":
            alive[k[:3]].append(k[3])
    for section, practices in alive.items():
        old = (*section, 0)
        if old in db_courses and old not in rows:
            new = (*section, min(practices))
            if new not in db_courses:
                db_courses[old].practice_division = new[3]
                db_courses[new] = db_courses.pop(old)
                counts["renumbered"] += 1
    session.flush()
    next_bid = (session.scalar(select(func.max(Bid.id))) or 0) + 1

    # 다시 채울 DB 분반의 대상 학년, 교수, 수업 시간을 먼저 한꺼번에 지운다
    refill = [db_courses[k].id for k in rows if k in db_courses]
    _delete_rows(session, (CourseTargetGrade, CourseProfessor, CourseTime), refill)
    with_bids = set(session.scalars(select(Bid.course_id).distinct()))

    for k, r in rows.items():
        counts["closed"] += r["closed"] == "1"
        target = db_courses.get(k)
        capacity, max_mileage = _int_or_none(r["capacity"]), _int_or_none(r["max_mileage"])
        has_mileage = capacity is not None and max_mileage is not None
        if target is None:
            look.semester(k[0])
            target = Course(
                semester=k[0],
                course_code_id=look.code(k[1]),
                title=r["title"],
                credits=float(r["credits"] or 0),
                division=k[2],
                practice_division=k[3],
            )
            session.add(target)
            session.flush()
            db_courses[k] = target
            counts["new_classes"] += 1
            counts["new_without_mileage"] += not has_mileage
        # 정원이 비어 있는 분반에 공식 마일리지 결과가 새로 생기면
        # 정원·상한·전공자 정원·학년 정원을 채운다. 신청 기록은 아래에서 넣는다.
        # 이미 정원이 있는 분반 (레포나 앞서 받은 결과) 은 건드리지 않는다
        if target.capacity is None and has_mileage:
            filled_before = target.id in with_bids
            target.capacity = capacity
            target.max_mileage = max_mileage
            target.major_quota = int(r["major_quota"] or 0)
            have = set(
                session.scalars(
                    select(CourseGradeQuota.grade).where(CourseGradeQuota.course_id == target.id)
                )
            )
            for q in quotas.get(k, []):
                if int(q["grade"]) not in have:
                    session.add(
                        CourseGradeQuota(
                            course_id=target.id, grade=int(q["grade"]), quota=int(q["quota"])
                        )
                    )
            counts["mileage_filled"] += 1
            counts["mileage_filled_had_bids"] += filled_before

        target.closed = r["closed"] == "1"
        _sync_offerings(
            session, look, target, [r, *listings.get(k, [])], existing_offerings, counts
        )

        # 그 학기의 과목명, 학점, 대상 학년 (학기·개설 단위마다 다를 수 있다)
        target.title = r["title"] or target.title
        target.credits = float(r["credits"] or 0)
        grades = {int(g) for g in r["target_grades"].split()} or {0}
        for g in sorted(grades):
            session.add(CourseTargetGrade(course_id=target.id, grade=g))
        for professor_id in look.professors_of(r["professor"]):
            session.add(CourseProfessor(course_id=target.id, professor_id=professor_id))
        seen = set()
        for t in times.get(k, []):
            slot = (int(t["day"]), int(t["period"]))
            if slot in seen:
                continue
            seen.add(slot)
            session.add(
                CourseTime(
                    course_id=target.id,
                    day=slot[0],
                    period=slot[1],
                    classroom_id=rooms.get(t["classroom"]),
                )
            )
        counts["times"] += len(seen)
        counts["filled"] += 1

        if target.id not in with_bids and target.capacity is not None:
            for b in bids.get(k, []):
                session.add(
                    Bid(
                        id=next_bid,
                        course_id=target.id,
                        grade=int(b["grade"]),
                        is_in_major=b["is_in_major"] == "1",
                        mileage=int(b["mileage"]),
                        requested=int(b["requested"]),
                        is_graduate=b["is_graduate"] == "1",
                        is_first=b["is_first"] == "1",
                        is_registered=b["is_registered"] == "1",
                        credit_completion_rate=float(b["credit_completion_rate"]),
                        earned_bef_per_allowed=float(b["earned_bef_per_allowed"]),
                    )
                )
                next_bid += 1
                counts["new_bids"] += 1
    counts["classrooms"] = len(set(rooms.values()))
    return dict(counts)


def main() -> None:
    with Session(make_sync_engine()) as session, session.begin():
        counts = load_classes(session)
    print(
        f"교수·시간을 채운 분반 {counts.get('filled', 0)}, 새 분반 {counts.get('new_classes', 0)}"
        f" (그중 정원·상한 없음 {counts.get('new_without_mileage', 0)}),"
        f" 정원을 새로 채운 분반 {counts.get('mileage_filled', 0)}"
        f" (그중 신청 기록이 이미 있던 분반 {counts.get('mileage_filled_had_bids', 0)}),"
        f" 수업 시간 {counts.get('times', 0)}칸, 강의실 {counts.get('classrooms', 0)},"
        f" 새 개설 목록 {counts.get('new_offerings', 0)}, 새 신청 기록 {counts.get('new_bids', 0)},"
        f" 실습 분반 번호를 바꾼 레포 분반 {counts.get('renumbered', 0)},"
        f" 공식 값으로 바꾼 이수구분 {counts.get('fixed_classifications', 0)},"
        f" 공식 목록에 없어 지운 개설 단위 {counts.get('removed_offerings', 0)},"
        f" 음수 교시라 지운 분반 {counts.get('odd_times_deleted', 0)},"
        f" 음수 교시라 넣지 않은 분반 {counts.get('odd_times_skipped', 0)},"
        f" 폐강 표시한 분반 {counts.get('closed', 0)}"
    )


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
