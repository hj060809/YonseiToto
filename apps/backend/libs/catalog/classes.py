"""crawl/ 의 수업시간표 CSV 로 분반 정보를 DB 에 채운다.

    crawl/classes.csv, class_times.csv, class_grade_quotas.csv, bids.csv
        crawl/course/crawl.py 가 만든다
    crawl/classrooms.csv   강의실 문자열 → 건물·호수. crawl/buildings/classrooms.py 가 만든다

실행 (apps/backend 에서, `python -m libs.catalog.load` 다음. 건물이 있어야 강의실을 넣는다)
    python -m libs.catalog.classes

DB 에 이미 있는 학기별 과목 (예전 마일리지 데이터)
    교수, 수업 시간·강의실, 그 학기의 과목명과 대상 학년을 채운다.
    정원, 마일리지 상한, 학점, 신청 기록은 그대로 둔다.
    예전 데이터는 실습 분반을 나누지 않았다 (practice_division 이 모두 0).
    그래서 실습 분반 0 이 CSV 에 없으면 (학기, 과목, 분반) 이 같은 줄 중
    실습 분반 번호가 가장 작은 줄을 그 분반에 쓴다.
DB 에 없는 학기별 과목
    정원과 마일리지 상한이 있는 줄 (마일리지 결과까지 받은 분반) 만 새로 넣는다.
    학기, 학정 번호, 이수구분, 개설 단위가 없으면 만들고 학년 정원과 신청 기록도 넣는다.
개설 목록 (course_offerings) 은 class_offerings.csv 의 교차 개설 목록을 모두 넣는다.
교수 칸은 '지창구,도지환' 처럼 여러 명이면 쉼표로 나눠 course_professor 에 한 명씩 넣는다.

여러 번 돌려도 된다. 수업 시간은 지우고 다시 넣고, 신청 기록은 그 분반에 하나도 없을 때만 넣는다.
온라인 수업은 건물 없는 온라인 강의실에 잇는다. 그중 OVERLAP_ROOMS 는 겹쳐도 되는 강의실로 표시한다.
강의실 문자열이 건물에 이어지지 않으면 (스포츠 시설, T.B.A. 등) 수업 시간의 강의실을 비운다.
개설 단위는 이름이 개설학과 코드(예: 0301)이거나 개설학과 이름인 것을 찾고,
없으면 코드를 이름으로 해서 만든다.
"""

import csv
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
    rows = sorted(_rows("classes.csv"), key=_key)
    first_practice = {}  # (학기, 과목, 분반) → CSV 에서 가장 작은 실습 분반 번호
    for r in rows:
        k = _key(r)
        first_practice.setdefault(k[:3], k[3])
    next_bid = (session.scalar(select(func.max(Bid.id))) or 0) + 1
    counts = defaultdict(int)

    for r in rows:
        k = _key(r)
        target = db_courses.get(k)
        if target is None and k[3] == first_practice[k[:3]]:
            target = db_courses.get((*k[:3], 0))
        if target is None:
            # 정원·상한이 비거나 0 이면 마일리지 신청을 받지 않는 분반이다
            if not int(r["capacity"] or 0) or not int(r["max_mileage"] or 0):
                counts["skipped"] += 1
                continue
            look.semester(k[0])
            target = Course(
                semester=k[0],
                course_code_id=look.code(k[1]),
                title=r["title"],
                credits=int(float(r["credits"])),
                division=k[2],
                practice_division=k[3],
                capacity=int(r["capacity"]),
                max_mileage=int(r["max_mileage"]),
                major_quota=int(r["major_quota"] or 0),
            )
            session.add(target)
            session.flush()
            db_courses[k] = target
            for q in quotas.get(k, []):
                quota = CourseGradeQuota(
                    course_id=target.id, grade=int(q["grade"]), quota=int(q["quota"])
                )
                session.add(quota)
            counts["new_classes"] += 1

        # 개설 목록: 공식 목록에 있는 개설 단위를 더한다. 이미 있는 단위는 그대로 둔다
        # (레포 값과 공식 값이 다른 이수구분은 레포 값을 둔다). 새 과목은 CSV 줄의 단위가 대표
        have = existing_offerings[target.id]
        for o in [r, *listings.get(k, [])]:
            unit = look.unit(o["offering_unit_code"], o["offering_unit"])
            if unit in have:
                continue
            row = CourseOffering(
                course_id=target.id,
                offering_unit_id=unit,
                classification_id=look.classification(o["classification"]),
                sort=len(have),
            )
            session.add(row)
            have[unit] = row
            counts["new_offerings"] += 1

        # 그 학기의 과목명과 대상 학년 (학기·개설 단위마다 다를 수 있다)
        target.title = r["title"] or target.title
        grades = {int(g) for g in r["target_grades"].split()} or {0}
        session.execute(delete(CourseTargetGrade).where(CourseTargetGrade.course_id == target.id))
        for g in sorted(grades):
            session.add(CourseTargetGrade(course_id=target.id, grade=g))
        session.execute(delete(CourseProfessor).where(CourseProfessor.course_id == target.id))
        for professor_id in look.professors_of(r["professor"]):
            session.add(CourseProfessor(course_id=target.id, professor_id=professor_id))
        session.execute(delete(CourseTime).where(CourseTime.course_id == target.id))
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

        has_bids = session.scalar(
            select(func.count()).select_from(Bid).where(Bid.course_id == target.id)
        )
        if not has_bids:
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
        empty = session.scalar(
            select(func.count())
            .select_from(Course)
            .where(~select(CourseProfessor).where(CourseProfessor.course_id == Course.id).exists())
        )
    print(
        f"교수·시간을 채운 분반 {counts.get('filled', 0)}, 새 분반 {counts.get('new_classes', 0)},"
        f" 수업 시간 {counts.get('times', 0)}칸, 강의실 {counts.get('classrooms', 0)},"
        f" 새 개설 목록 {counts.get('new_offerings', 0)},"
        f" 새 신청 기록 {counts.get('new_bids', 0)}, 건너뛴 줄 {counts.get('skipped', 0)}."
        f" 교수가 빈 과목 {empty}"
    )


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
