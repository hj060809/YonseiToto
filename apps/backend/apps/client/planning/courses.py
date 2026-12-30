"""2단계 과목 고르기: 과목 검색, 내 전공 추천, 고른 과목 저장.

다음 학기 개설 목록은 아직 없다.
그래서 같은 학기(1학기 또는 2학기)의 가장 최근 개설 목록에서 고른다.
한 과목은 (학정 번호, 과목 이름)으로 가리킨다.
UT세미나처럼 번호 하나에 이름이 여럿인 과목이 있어서다.
"""

from dataclasses import dataclass

from sqlalchemy import case, delete, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from apps.client.semester.service import (
    DEFAULT_MAX_CREDITS,
    MAX_CREDITS_LIMIT,
    semester_number,
    target_semester,
)
from libs.database.models.account import User
from libs.database.models.catalog import (
    Classification,
    Course,
    CourseCode,
    CourseOffering,
    CourseTargetGrade,
    Department,
    OfferingUnit,
)
from libs.database.models.planning import SemesterArea, SemesterCourse
from libs.database.models.semester import SemesterStatus
from libs.graphql import BusinessException

# required: 꼭 들어요, wanted: 듣고 싶어요, optional: 되면 좋아요, excluded: 빼 주세요
LEVELS = ("required", "wanted", "optional", "excluded")
MAX_COURSES = 20
MAX_EXCLUDED = 20
MAX_AREAS = 6
MAX_AREA_COUNT = 6
# 내 전공 학과가 연 과목만 영역으로 치는 이수구분 (학부 과목, UIC 과목 포함)
MAJOR_AREAS = ("전필", "전기", "전선", "학필", "학기", "MR", "ME", "CC", "UICE")
# 전공 영역 다음에 이 순서로 보여 준다. 나머지는 과목이 많은 순서
COMMON_AREAS = ("대교", "필교", "선교", "교기", "계기", "일반")
# 이수구분 약칭의 풀이. 없는 약칭은 그대로 보여 준다
AREA_LABELS = {
    "전필": "전공필수",
    "전기": "전공기초",
    "전선": "전공선택",
    "학필": "학부필수",
    "학기": "학부기초",
    "대교": "대학교양",
    "필교": "필수교양",
    "선교": "선택교양",
    "교기": "교양기초",
    "계기": "계열기초",
    "일반": "일반선택",
    "교직": "교직",
}
SEARCH_LIMIT = 30


@dataclass(frozen=True)
class CourseOption:
    course_code_id: int
    code: str
    title: str
    credits: float
    classification: str
    department_name: str | None
    is_my_major: bool


def reference_statement():
    """고를 목록으로 쓸 학기를 찾는 select.

    다음 학기와 같은 학기 (1학기 / 2학기) 중 DB 에서 가장 최근. 예: 다음 학기가 2027-1 이면 2026-1.
    마일리지 예측 (apps/client/mileage/service.py) 도 이 학기까지만 쓴다.
    """
    _, term = target_semester()
    parity = 1 if term == 1 else 0  # 학기 번호 = 연도×2−1 (1학기, 홀수), 연도×2 (2학기, 짝수)
    return select(func.max(Course.semester)).where(Course.semester % 2 == parity)


async def reference_semester(db: AsyncSession) -> int | None:
    return await db.scalar(reference_statement())


def current_semester_number() -> int:
    return semester_number(*target_semester())


async def my_offering_ids(db: AsyncSession, user: User) -> list[int]:
    """소속 학과와 이중전공의 과목 학과 번호. 이 학과가 연 과목은 전공자로 계산된다."""
    profile = user.profile
    if profile is None:
        return []
    ids = [profile.department_id]
    ids += [m.department_id for m in profile.majors if m.kind == "double"]
    rows = await db.execute(select(OfferingUnit.id).where(OfferingUnit.department_id.in_(ids)))
    return list(rows.scalars())


def _options_query(semester: int, mine: list[int] | set[int] = ()):
    """한 과목 (학정 번호, 과목명) 에 한 줄.

    교차 개설이면 개설 목록이 여럿이다. 내 학과가 연 목록이 있으면 그 목록의 이수구분과 학과를,
    없으면 대표 목록 (sort 0) 의 값을 보여 준다.
    내 학과가 연 목록이 하나라도 있으면 내 전공 과목이다.
    """
    mine_row = CourseOffering.offering_unit_id.in_(list(mine))
    first_row = CourseOffering.sort == 0

    def pick(column):
        return func.coalesce(
            func.min(case((mine_row, column))),
            func.min(case((first_row, column))),
            func.min(column),
        )

    return (
        select(
            CourseCode.id.label("course_code_id"),
            CourseCode.code,
            Course.title,
            func.max(Course.credits).label("credits"),
            pick(Classification.name).label("classification"),
            pick(Department.name).label("department_name"),
            func.max(case((mine_row, 1), else_=0)).label("is_mine"),
        )
        .select_from(Course)
        .join(CourseCode, CourseCode.id == Course.course_code_id)
        .join(CourseOffering, CourseOffering.course_id == Course.id)
        .join(Classification, Classification.id == CourseOffering.classification_id)
        .join(OfferingUnit, OfferingUnit.id == CourseOffering.offering_unit_id)
        .outerjoin(Department, Department.id == OfferingUnit.department_id)
        .where(Course.semester == semester, Course.closed.is_(False))
        .group_by(CourseCode.id, CourseCode.code, Course.title)
    )


def _option(row) -> CourseOption:
    return CourseOption(
        course_code_id=row.course_code_id,
        code=row.code,
        title=row.title,
        credits=row.credits,
        classification=row.classification,
        department_name=row.department_name,
        is_my_major=bool(row.is_mine),
    )


async def search(db: AsyncSession, user: User, query: str) -> list[CourseOption]:
    """과목 이름이나 학정 번호로 찾는다. 띄어쓰기와 대소문자는 무시. 내 전공이 먼저."""
    needle = "".join(query.split()).lower()[:50]
    semester = await reference_semester(db)
    if len(needle) < 2 or semester is None:
        return []
    mine = await my_offering_ids(db, user)
    title = func.lower(func.replace(Course.title, " ", ""))
    code = func.lower(CourseCode.code)
    statement = (
        _options_query(semester, mine)
        .where(
            or_(
                title.contains(needle, autoescape=True),
                code.contains(needle, autoescape=True),
            )
        )
        .order_by(
            case(
                (func.max(case((CourseOffering.offering_unit_id.in_(mine), 1), else_=0)) == 1, 0),
                else_=1,
            ),
            Course.title,
            CourseCode.code,
        )
        .limit(SEARCH_LIMIT)
    )
    return [_option(r) for r in (await db.execute(statement)).all()]


async def suggestions(db: AsyncSession, user: User, grade: int) -> list[CourseOption]:
    """내 전공에서 내 학년까지가 대상인 과목 (대상 학년 0 은 전학년).

    내 학년 과목, 전학년 과목, 아래 학년 과목 순서. 그 안에서는 전공필수와 전공기초가 먼저.
    """
    semester = await reference_semester(db)
    mine = await my_offering_ids(db, user)
    if semester is None or not mine:
        return []
    grade = min(grade, 4)
    fit = func.max(
        case((CourseTargetGrade.grade == grade, 2), (CourseTargetGrade.grade == 0, 1), else_=0)
    )
    rank = case(
        (func.min(Classification.name).in_(("전필", "MR")), 0),
        (func.min(Classification.name) == "전기", 1),
        else_=2,
    )
    statement = (
        _options_query(semester, mine)
        .join(
            CourseTargetGrade,
            CourseTargetGrade.course_id == Course.id,
        )
        .where(
            CourseOffering.offering_unit_id.in_(mine),
            CourseTargetGrade.grade <= grade,
        )
        .order_by(fit.desc(), rank, CourseCode.code, Course.title)
        .limit(SEARCH_LIMIT)
    )
    return [_option(r) for r in (await db.execute(statement)).all()]


async def _find(
    db: AsyncSession, semester: int, course_code_id: int, title: str, mine: set[int] = frozenset()
):
    statement = _options_query(semester, mine).where(
        CourseCode.id == course_code_id, Course.title == title
    )
    return (await db.execute(statement)).first()


@dataclass(frozen=True)
class AreaOption:
    name: str
    label: str
    course_count: int
    is_major: bool


async def areas(db: AsyncSession, user: User) -> list[AreaOption]:
    """고를 수 있는 영역과 그 영역의 과목 수. 전공 영역은 내 전공 과목만 센다."""
    semester = await reference_semester(db)
    if semester is None:
        return []
    mine = await my_offering_ids(db, user)
    # 이수구분과 개설 학과는 같은 개설 목록 줄에서 본다
    in_scope = or_(
        Classification.name.not_in(MAJOR_AREAS), CourseOffering.offering_unit_id.in_(mine)
    )
    rows = await db.execute(
        select(Classification.name, func.count(func.distinct(Course.course_code_id)))
        .select_from(Course)
        .join(CourseOffering, CourseOffering.course_id == Course.id)
        .join(Classification, Classification.id == CourseOffering.classification_id)
        .where(Course.semester == semester, Course.closed.is_(False), in_scope)
        .group_by(Classification.name)
    )
    options = [
        AreaOption(name, AREA_LABELS.get(name, name), count, name in MAJOR_AREAS)
        for name, count in rows.all()
    ]

    def order(a: AreaOption):
        common = COMMON_AREAS.index(a.name) if a.name in COMMON_AREAS else len(COMMON_AREAS)
        return (not a.is_major, common, -a.course_count, a.name)

    return sorted(options, key=order)


@dataclass(frozen=True)
class AreaChoice:
    area: str
    count: int


async def selected_areas(db: AsyncSession, user: User) -> list[AreaChoice]:
    rows = await db.execute(
        select(SemesterArea)
        .where(SemesterArea.user_id == user.id, SemesterArea.semester == current_semester_number())
        .order_by(SemesterArea.sort)
    )
    return [AreaChoice(r.area, r.count) for r in rows.scalars()]


@dataclass(frozen=True)
class Choice:
    course_code_id: int
    title: str
    level: str
    is_retake: bool


async def selected(db: AsyncSession, user: User) -> list[tuple[SemesterCourse, CourseOption]]:
    semester = await reference_semester(db)
    if semester is None:
        return []
    mine = set(await my_offering_ids(db, user))
    rows = (
        await db.execute(
            select(SemesterCourse)
            .where(
                SemesterCourse.user_id == user.id,
                SemesterCourse.semester == current_semester_number(),
            )
            .order_by(SemesterCourse.sort)
        )
    ).scalars()
    result = []
    for row in rows:
        found = await _find(db, semester, row.course_code_id, row.title, mine)
        if found is not None:
            result.append((row, _option(found)))
    return result


async def save(
    db: AsyncSession,
    user: User,
    choices: list[Choice],
    area_choices: list[AreaChoice],
    max_credits: int | None = None,
) -> None:
    """이번 학기의 선택을 통째로 바꾼다. 1단계(이번 학기 정보)를 저장한 뒤에만 된다.
    최대 학점은 1단계에서 정한다. max_credits 는 예전 화면이 보내는 값이라 오면 그대로 저장한다."""
    number = current_semester_number()
    status = await db.get(SemesterStatus, (user.id, number))
    if status is None:
        raise BusinessException("이번 학기 정보를 먼저 저장해 주세요.", "NO_SEMESTER_STATUS")
    if max_credits is not None and not 1 <= max_credits <= MAX_CREDITS_LIMIT:
        raise BusinessException("최대 학점을 다시 골라 주세요.", "INVALID_CREDITS")
    limit = max_credits or status.max_credits or DEFAULT_MAX_CREDITS
    excluded = [c for c in choices if c.level == "excluded"]
    if len(choices) - len(excluded) > MAX_COURSES:
        raise BusinessException(f"과목은 {MAX_COURSES}개까지 고를 수 있어요.", "TOO_MANY_COURSES")
    if len(excluded) > MAX_EXCLUDED:
        raise BusinessException(
            f"빼는 과목은 {MAX_EXCLUDED}개까지 고를 수 있어요.", "TOO_MANY_EXCLUDED"
        )
    if len({c.course_code_id for c in choices}) != len(choices):
        raise BusinessException("같은 과목을 두 번 고를 수 없어요.", "DUPLICATE_COURSE")
    if any(c.level not in LEVELS for c in choices):
        raise BusinessException("과목의 중요도를 다시 골라 주세요.", "INVALID_LEVEL")
    await _check_areas(db, user, area_choices)

    semester = await reference_semester(db)
    required_credits = 0
    for choice in choices:
        found = semester and await _find(db, semester, choice.course_code_id, choice.title)
        if not found:
            raise BusinessException("목록에 없는 과목이 있어요.", "UNKNOWN_COURSE")
        if choice.level == "required":
            required_credits += found.credits
    if required_credits > limit:
        raise BusinessException(
            f"꼭 듣는 과목만 {required_credits}학점이에요."
            " 이번 학기 정보에서 최대 학점을 늘려 주세요.",
            "REQUIRED_OVER_MAX",
        )

    await db.execute(
        delete(SemesterCourse).where(
            SemesterCourse.user_id == user.id, SemesterCourse.semester == number
        )
    )
    db.add_all(
        SemesterCourse(
            user_id=user.id,
            semester=number,
            course_code_id=c.course_code_id,
            title=c.title,
            level=c.level,
            is_retake=c.is_retake and c.level != "excluded",
            sort=i,
        )
        for i, c in enumerate(choices)
    )
    await db.execute(
        delete(SemesterArea).where(SemesterArea.user_id == user.id, SemesterArea.semester == number)
    )
    db.add_all(
        SemesterArea(user_id=user.id, semester=number, area=a.area, count=a.count, sort=i)
        for i, a in enumerate(area_choices)
    )
    if max_credits is not None:
        status.max_credits = max_credits
    await db.flush()


async def _check_areas(db: AsyncSession, user: User, area_choices: list[AreaChoice]) -> None:
    if len(area_choices) > MAX_AREAS:
        raise BusinessException(f"영역은 {MAX_AREAS}개까지 고를 수 있어요.", "TOO_MANY_AREAS")
    if len({a.area for a in area_choices}) != len(area_choices):
        raise BusinessException("같은 영역을 두 번 고를 수 없어요.", "DUPLICATE_AREA")
    if not area_choices:
        return
    available = {a.name: a.course_count for a in await areas(db, user)}
    for a in area_choices:
        if a.area not in available:
            raise BusinessException("목록에 없는 영역이 있어요.", "UNKNOWN_AREA")
        if not 1 <= a.count <= min(MAX_AREA_COUNT, available[a.area]):
            raise BusinessException(
                f"{AREA_LABELS.get(a.area, a.area)} 과목 수를 다시 골라 주세요.",
                "INVALID_AREA_COUNT",
            )
