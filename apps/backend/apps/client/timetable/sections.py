"""시간표 엔진의 재료: 한 학기 개설 분반 (timetable.Section), 건물·앵커 좌표, 화면용 분반 정보."""

from collections import Counter, defaultdict
from dataclasses import dataclass, field

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from timetable import geo, rating
from timetable import input as tt

from apps.client.timetable import popularity
from libs.database.models.catalog import Anchor as AnchorPlace
from libs.database.models.catalog import (
    Building,
    Classroom,
    Course,
    CourseCode,
    CourseOffering,
    CourseProfessor,
    CourseTime,
    Professor,
)


@dataclass
class Detail:
    """화면에 보여 줄 분반 정보 (엔진은 쓰지 않는다)."""

    code: str  # 학정 번호 (예: MAT2103)
    practice_division: int  # 실습 분반 (없으면 0)
    professors: list[str]  # 교수 이름 (없으면 빈 목록 = 미정)
    rooms: list[str]  # 강의실 이름 (수업 시간 순서, 겹치지 않게. 강의실 미정은 뺀다)


# 위치 점수용 앵커 → 기준 위치 (anchors 표의 신촌 캠퍼스 이름). 앞은 정문, 뒤는 후문(북문)
ANCHOR_NAMES = {"front": "정문", "back": "북문"}
ANCHOR_CAMPUS = "신촌"


@dataclass
class Loaded:
    sections: list["tt.Section"]
    titles: dict[tuple[int, int, int], str]
    # 건물 번호 (엔진용 정수) → 좌표, 앵커 → 좌표
    building_points: dict
    anchor_points: dict
    # 건물 번호 (엔진용 정수) → 건물 이름
    building_names: dict[int, str] = field(default_factory=dict)
    # (학정 번호, 분반, 실습 분반) → 화면에 보여 줄 분반 정보
    details: dict[tuple[int, int, int], Detail] = field(default_factory=dict)
    # 캠퍼스 이름 → Section.campus 번호
    campuses: dict[str, int] = field(default_factory=dict)


def _grid(
    buildings: list, anchors: list
) -> tuple[dict[str, tuple[float, float]], dict[tuple[str, str], tuple[float, float]]]:
    """건물·기준 위치의 격자 좌표. 기준 캠퍼스의 문(기준 위치)들이 격자를 채운다.
    건물 좌표는 캠퍼스가 잘못 적힌 것이 있어서 (예: 국제캠퍼스 자리의 신촌 건물)
    틀로 쓰지 않는다."""
    frame = [(a.latitude, a.longitude) for a in anchors if a.campus == ANCHOR_CAMPUS] or [
        (b.latitude, b.longitude) for b in buildings
    ]
    if not frame:
        return {}, {}
    point = geo.projection(frame)
    return (
        {b.id: point(b.latitude, b.longitude) for b in buildings},
        {(a.campus, a.name): point(a.latitude, a.longitude) for a in anchors},
    )


async def load_sections(db: AsyncSession, semester: int) -> Loaded:
    """참고 학기의 분반 (교수, 수업 시간, 강의 건물, 캠퍼스) 과 위치 점수용 좌표.

    건물은 그 분반 수업 시간들의 강의실 건물 중 가장 많이 쓰는 것이다.
    겹쳐도 되는 강의실 (classrooms.allows_overlap, 동영상콘텐츠 등) 의 칸은
    overlap_times 로 따로 둔다.
    교수가 없으면 0 (여러 명이면 번호가 가장 작은 교수).
    학생 선호도 (rating) 는 그 분반 교수들의 선호도 평균이다 (apps/client/timetable/popularity.py).
    강의실이 없으면 건물·캠퍼스를 None 으로 둔다 (엔진이 모르는 값으로 다룬다).
    """
    rows = (
        await db.execute(
            select(
                Course.id,
                Course.title,
                Course.course_code_id,
                Course.division,
                Course.practice_division,
                Course.credits,
                CourseCode.code,
            )
            .join(CourseCode, CourseCode.id == Course.course_code_id)
            # 폐강 분반은 시간표 후보로 쓰지 않는다
            .where(Course.semester == semester, Course.closed.is_(False))
        )
    ).all()
    times = (
        await db.execute(
            select(
                CourseTime.course_id,
                CourseTime.day,
                CourseTime.period,
                Classroom.building_id,
                Classroom.allows_overlap,
                Classroom.name.label("room"),
            )
            .join(Course, Course.id == CourseTime.course_id)
            .outerjoin(Classroom, Classroom.id == CourseTime.classroom_id)
            .where(Course.semester == semester)
            .order_by(CourseTime.course_id, CourseTime.day, CourseTime.period)
        )
    ).all()
    buildings = (await db.scalars(select(Building).order_by(Building.id))).all()
    anchors = (await db.scalars(select(AnchorPlace))).all()
    # 개설 목록 (교차 개설이면 여럿). 대표 (sort 0) 가 먼저
    offerings: dict[int, list] = defaultdict(list)
    for o in (
        await db.execute(
            select(
                CourseOffering.course_id,
                CourseOffering.offering_unit_id,
                CourseOffering.classification_id,
            )
            .join(Course, Course.id == CourseOffering.course_id)
            .where(Course.semester == semester)
            .order_by(CourseOffering.course_id, CourseOffering.sort)
        )
    ).all():
        offerings[o.course_id].append(o)
    teachers: dict[int, list[int]] = defaultdict(list)
    names: dict[int, list[str]] = defaultdict(list)
    for course_id, professor_id, name in (
        await db.execute(
            select(CourseProfessor.course_id, CourseProfessor.professor_id, Professor.name)
            .join(Course, Course.id == CourseProfessor.course_id)
            .join(Professor, Professor.id == CourseProfessor.professor_id)
            .where(Course.semester == semester)
            .order_by(CourseProfessor.course_id, CourseProfessor.professor_id)
        )
    ).all():
        teachers[course_id].append(professor_id)
        names[course_id].append(name)
    # 엔진은 분반마다 교수 한 명을 본다. 여러 교수가 함께 가르치면 번호가 가장 작은 교수
    professor = {course_id: min(ids) for course_id, ids in teachers.items()}
    liked = await popularity.professor_scores(db)

    slots: dict[int, list] = defaultdict(list)
    overlap: dict[int, list] = defaultdict(list)  # 겹쳐도 되는 칸 (동영상콘텐츠 등)
    used: dict[int, Counter] = defaultdict(Counter)
    rooms: dict[int, list[str]] = defaultdict(list)
    for t in times:
        if t.room and t.room not in rooms[t.course_id]:
            rooms[t.course_id].append(t.room)
        (overlap if t.allows_overlap else slots)[t.course_id].append(tt.TimeSlot(t.day, t.period))
        if t.building_id:
            used[t.course_id][t.building_id] += 1

    number = {b.id: i for i, b in enumerate(buildings, start=1)}
    campus_number = {c: i for i, c in enumerate(sorted({b.campus for b in buildings}), start=1)}
    campus_of = {b.id: campus_number[b.campus] for b in buildings}

    sections = []
    for r in rows:
        building = used[r.id].most_common(1)[0][0] if used[r.id] else None
        sections.append(
            tt.Section(
                course_code=r.course_code_id,
                division=r.division,
                practice_division=r.practice_division,
                credits=r.credits,
                professor=professor.get(r.id, 0),
                classifications=tuple(o.classification_id for o in offerings[r.id]),
                departures=tuple(o.offering_unit_id for o in offerings[r.id]),
                times=tuple(slots[r.id]),
                overlap_times=tuple(overlap[r.id]),
                building=number.get(building),
                campus=campus_of.get(building),
                rating=rating.section_score(liked, teachers.get(r.id, [])),
            )
        )

    points, anchor_xy = _grid(buildings, anchors)
    anchor_points = {
        tt.Anchor(key): anchor_xy[(ANCHOR_CAMPUS, name)]
        for key, name in ANCHOR_NAMES.items()
        if (ANCHOR_CAMPUS, name) in anchor_xy
    }
    return Loaded(
        sections=sections,
        titles={(r.course_code_id, r.division, r.practice_division): r.title for r in rows},
        building_points={number[k]: v for k, v in points.items()},
        anchor_points=anchor_points,
        building_names={number[b.id]: b.name for b in buildings},
        campuses=campus_number,
        details={
            (r.course_code_id, r.division, r.practice_division): Detail(
                r.code, r.practice_division, names.get(r.id, []), rooms.get(r.id, [])
            )
            for r in rows
        },
    )
