"""2~4단계 GraphQL 타입. TimeSlot 은 시간표와 마일리지도 쓴다."""

import strawberry

from apps.client.planning import courses as plan


@strawberry.type
class CourseOption:
    course_code_id: int
    code: str
    title: str
    credits: float
    classification: str
    # 학생 학과와 이어지지 않는 개설 학과(교양 등)는 null
    department_name: str | None
    is_my_major: bool


@strawberry.type
class SelectedCourse:
    course: CourseOption
    # required(꼭), wanted(듣고 싶음), optional(되면 좋음), excluded(빼 주세요)
    level: str
    is_retake: bool


@strawberry.type
class AreaOption:
    # 이수구분 약칭 (예: 대교)
    name: str
    # 풀어 쓴 이름 (예: 대학교양)
    label: str
    # 고를 수 있는 과목 수. 전공 영역은 내 전공 과목만 센다
    course_count: int
    is_major: bool


@strawberry.type
class AreaChoice:
    area: str
    count: int


@strawberry.type
class CoursePlan:
    year: int
    term: int
    # 1단계를 저장했는가. 아니면 화면은 1단계로 보낸다
    has_status: bool
    # 과목 목록을 가져온 학기
    list_year: int | None
    list_term: int | None
    max_credits: int
    selected: list[SelectedCourse]
    suggestions: list[CourseOption]
    areas: list[AreaOption]
    selected_areas: list[AreaChoice]


@strawberry.input
class CourseChoiceInput:
    course_code_id: int
    title: str
    level: str
    is_retake: bool = False


@strawberry.type(name="TimeSlot")
class TimeSlotType:
    # 0 = 월 ... 5 = 토
    day: int
    # 1 부터
    period: int
    # blocked(수업 불가), avoid(피하고 싶음), prefer(좋음)
    # 과목 시간이면 class(수업), online(다른 수업과 겹쳐도 되는 동영상 강의 칸)
    kind: str


@strawberry.type
class TimePlan:
    year: int
    term: int
    # 1단계를 저장했는가. 아니면 화면은 1단계로 보낸다
    has_status: bool
    # 이번 학기 값이 없어 지난 학기 값을 채웠는가
    from_previous: bool
    slots: list[TimeSlotType]
    free_days: list[int]
    keep_meal_time: bool
    max_classes_per_day: int | None
    max_consecutive: int | None


@strawberry.type
class PriorityPlan:
    year: int
    term: int
    has_status: bool
    # 이번 학기 값이 없어 지난 학기 값을 채웠는가
    from_previous: bool
    # 중요한 순서: admission, rating(학생 선호도), location, time, free_day
    priorities: list[str]
    # top_first(중요한 과목 확실히) 또는 balanced(골고루 붙기)
    allocation: str
    # front(앞, 정문 쪽), back(뒤, 후문 쪽). null 이면 어디든
    anchor: str | None


@strawberry.input
class TimeSlotInput:
    day: int
    period: int
    kind: str


@strawberry.input
class TimePlanInput:
    slots: list[TimeSlotInput]
    free_days: list[int]
    keep_meal_time: bool = False
    max_classes_per_day: int | None = None
    max_consecutive: int | None = None


@strawberry.input
class AreaChoiceInput:
    area: str
    count: int


def to_option(o: plan.CourseOption) -> CourseOption:
    return CourseOption(
        course_code_id=o.course_code_id,
        code=o.code,
        title=o.title,
        credits=o.credits,
        classification=o.classification,
        department_name=o.department_name,
        is_my_major=o.is_my_major,
    )
