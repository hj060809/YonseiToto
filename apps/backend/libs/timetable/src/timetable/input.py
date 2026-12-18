"""시간표 추천 요청의 입력 형식.

보장할 것
    1. 필수 과목들 (과목만 선택: 해당 과목 모든 분반, 분반까지: 해당 과목 해당 분반만 -> 최종적으로는 과목-분반 목록으로 가공)
    2. 제외할 것들
        - 제외할 과목
        - 제외할 교수
        - 제외할 시간대
        => 최종적으로 묶어서 과목-분반 블랙리스트로 통합
    3. 묶음 필수
        - 특정 영역에서 택 N개 무조건 보장
    4. 학점 범위
        - 무조건 채워야 하는 학점 범위
선호하는 것
    1. 듣고 싶은 것들
        - 선호하는 과목 종류 (예체능 종류, 실험 과목 등등, 이건 어떻게 구현할지 모름, 빼도 되고)
        - 듣고 싶은 교수
        - 듣고 싶은 시간대
    2. 빼고 싶은 시간대(공강 요일을 선택하면 해당 요일 전체를 빼고 싶은 시간대로)
    3. 식사 시간 확보 여부
    4. 하루 최대 수업 횟수
    5. 제한 연강 수
    + 우선순위: 수강 가능성, 학생 선호도, 위치, 선호 시간대, 공강,
    + 마일리지 배분 경향: 전체 균형, 선순위 과목 우선

형식
    TimetableRequest            요청 전체 = 학생 정보 + 보장할 것(Constraints) + 선호하는 것(Preferences)
    Section                     이번 학기 개설 분반 하나 (시간표 탐색의 재료). 요청이 아니라 서비스가 채운다
    StudentFit                  분반이 이 학생에게 어떤지 (필요도, 내 전공 분반, 지난 커트라인). 서비스가 채운다
    resolve(request, sections)  요청을 분반 단위로 가공한 ResolvedRequest 를 만든다
                                - 제외 과목·교수·시간대 → 분반 블랙리스트 하나. 모든 묶음의 후보에서 뺀다
                                - 필수 과목 → required 묶음 (그 과목 분반 중 정확히 1개)
                                - 묶음 필수 → required 묶음 (후보 과목 중 최소 N개)
                                - 듣고 싶은 과목 → optional 묶음 (그 과목 분반 중 0개 또는 1개)
                                - 나머지 선호 → ResolvedPreferences (시간표 점수용)

시간표 규칙 (탐색이 지켜야 할 것)
    - 모든 묶음에서 서로 다른 과목으로 minCount ~ maxCount 개
    - 같은 과목은 시간표 전체에서 한 번만 (묶음 사이에도. 듣고 싶은 과목이 묶음 필수 후보에 들어 있을 수 있다)
    - 수업 시간이 겹치지 않음
    - 같은 날 서로 다른 캠퍼스(신촌·국제 등) 수업이 없음 (Section.campus 가 있을 때)
    - 학점 합이 minCredits ~ maxCredits

위치 점수 (선호, 우선순위 '위치' 비중으로 전체 점수에 더한다)
    분반 → 건물(Section.building) → 건물 좌표 로 위치를 안다. 건물 좌표는 서비스 데이터다.
    모임 점수   같은 날 이어지는 수업 사이 거리(연강 이동) + 건물들이 중심점에서 흩어진 정도. 작을수록 좋다
    앵커 점수   앵커(학생이 고른 캠퍼스 앞·뒤·왼쪽·오른쪽 기준점)에서 건물까지 평균 거리. 앵커가 없으면 0
    위치 점수 = 모임 점수 + 앵커 점수
        앵커 있음 + 위치 순위 높음 → 앵커 주변으로 강하게 모임,  앵커 있음 + 순위 낮음 → 앵커 쪽으로 약하게
        앵커 없음 + 순위 높음 → 어디든 한곳에 모임,              앵커 없음 + 순위 낮음 → 위치 무시
    앵커는 끌어당기기만 하고 거르지 않는다 (앵커 근처에 원하는 과목이 없어도 시간표는 나온다).

식별자(학정 번호, 교수, 학과, 이수구분)는 모두 백엔드 DB 번호표의 번호(정수)다. 분반은 정수(1, 2, ...).
선호하는 과목 종류는 이수구분(classification) 번호로 받는다. 예체능·실험 같은 구분이 데이터에 생기면 그 번호를 쓴다.
"""
from dataclasses import dataclass, field
from enum import Enum

# ═══════════════════════════ 시간 ═══════════════════════════

DAYS = 6                        # 월(0) ~ 토(5)
MEAL_PERIODS = (4, 5)           # 식사 시간으로 볼 교시. 이 중 하나 이상 비면 식사 시간 확보 (학교 시간표에 맞춰 조정)


@dataclass(frozen=True)
class TimeSlot:
    """요일 하나 × 교시 하나."""
    day: int        # 0 = 월 ... 5 = 토
    period: int     # 교시 (1 부터)


# ═══════════════════════════ 개설 분반 (서비스가 채움) ═══════════════════════════

@dataclass(frozen=True)
class Section:
    """이번 학기 개설 분반 하나. 시간표 탐색과 resolve 의 재료."""
    course_code: int                # 학정 번호
    division: int                   # 분반
    credits: float                  # 학점 (0.5 학점 과목이 있다)
    professor: int                  # 교수
    classifications: tuple[int, ...]  # 이수구분들 (교차 개설이면 개설 학과마다 다를 수 있다)
    departures: tuple[int, ...]       # 개설 학과들 (교차 개설이면 여럿)
    times: tuple[TimeSlot, ...]     # 수업 시간들 (시간 충돌·시간 선호·공강·식사 검사에 쓴다)
    # 다른 수업과 겹쳐도 되는 수업 시간 (동영상콘텐츠 같은 녹화 강의 칸). 검사와 점수에서 빼고 화면에만 보인다
    overlap_times: tuple[TimeSlot, ...] = ()
    building: int | None = None     # 강의 건물 (위치 점수용. 강의실에서 알아낸다. 모르면 None)
    campus: int | None = None       # 캠퍼스 (같은 날 다른 캠퍼스 금지 규칙용. 모르면 None)
    rating: float = 0.5             # 학생 선호도 0~1 (교수의 지난 신청 쏠림으로 서비스가 추정. 모르면 0.5)
    # 실습 분반 (편람의 학정번호-분반-실습분반 의 마지막 번호. 없으면 0).
    # 같은 분반이라도 실습 분반마다 수업 시간이 다를 수 있어 따로 둔다
    practice_division: int = 0

    @property
    def key(self) -> tuple[int, int, int]:
        """(학정 번호, 분반, 실습 분반)."""
        return self.course_code, self.division, self.practice_division


# ═══════════════════════════ 보장할 것 ═══════════════════════════

@dataclass(frozen=True)
class CourseRef:
    """과목 하나 또는 분반 하나를 가리킨다."""
    course_code: int
    division: int | None = None     # None 이면 그 과목의 모든 분반


@dataclass
class Exclusions:
    """제외할 것들. resolve 가 분반 블랙리스트 하나로 합친다."""
    courses: list[int] = field(default_factory=list)          # 제외할 과목 (학정 번호)
    professors: list[int] = field(default_factory=list)       # 제외할 교수
    times: list[TimeSlot] = field(default_factory=list)       # 제외할 시간대. 이 시간에 수업이 하나라도 있는 분반 제외


@dataclass
class RequiredGroup:
    """묶음 필수: candidates 중 최소 count 개를 반드시 넣는다. 예: 교양 영역 A 에서 택 1."""
    candidates: list[CourseRef]     # 영역에 속한 과목·분반 (화면에서 영역을 고르면 서비스가 채운다)
    count: int = 1
    label: str = ""                 # 화면·오류 메시지에 보일 이름. 예: "교양 A". 비면 "묶음 필수 n번"


@dataclass
class Constraints:
    """보장할 것. 하나라도 어기는 시간표는 후보에서 뺀다."""
    required: list[CourseRef] = field(default_factory=list)   # 필수 과목들
    excluded: Exclusions = field(default_factory=Exclusions)
    groups: list[RequiredGroup] = field(default_factory=list)
    minCredits: int = 0                                        # 학점 범위 (이상)
    maxCredits: int = 18                                       # 학점 범위 (이하)


# ═══════════════════════════ 선호하는 것 ═══════════════════════════

class Priority(Enum):
    """선호 항목. Preferences.priorities 에 중요한 순서대로 넣는다."""
    ADMISSION = "admission"         # 수강 가능성 (합격 확률)
    RATING = "rating"               # 학생 선호도 (교수의 지난 신청 쏠림)
    LOCATION = "location"           # 위치 (이동 거리)
    TIME = "time"                   # 선호 시간대
    FREE_DAY = "free_day"           # 공강


class Anchor(Enum):
    """위치 앵커: 수업을 모으고 싶은 캠퍼스 쪽. 좌표는 서비스 데이터(resolve 의 anchor_points)로 준다."""
    FRONT = "front"                 # 앞 (정문 쪽)
    BACK = "back"                   # 뒤 (후문 쪽)
    LEFT = "left"                   # 왼쪽
    RIGHT = "right"                 # 오른쪽


class AllocationStyle(Enum):
    """마일리지 배분 경향. 배분기 선택으로 이어진다."""
    BALANCED = "balanced"           # 전체 균형: 중요도 × 합격 확률 합을 최대로 (기대효용 DP)
    TOP_FIRST = "top_first"         # 선순위 과목 우선: 상위 과목 합격 확률을 먼저 확보 (확률제약 DP)


@dataclass
class WantedCourse:
    """듣고 싶은 과목 하나와 그 중요도 (마일리지 배분의 Choice.weight 가 된다)."""
    course: CourseRef
    weight: float = 1.0


@dataclass
class Preferences:
    """선호하는 것. 시간표 후보의 점수를 매기는 데만 쓴다 (어겨도 후보에서 빼지 않음)."""
    wanted: list[WantedCourse] = field(default_factory=list)   # 듣고 싶은 과목
    classifications: list[int] = field(default_factory=list)  # 선호하는 과목 종류 (이수구분 번호)
    professors: list[int] = field(default_factory=list)       # 듣고 싶은 교수
    preferredTimes: list[TimeSlot] = field(default_factory=list)   # 듣고 싶은 시간대
    avoidTimes: list[TimeSlot] = field(default_factory=list)       # 빼고 싶은 시간대
    freeDays: list[int] = field(default_factory=list)         # 공강 요일. avoid_slots() 가 그 요일 전체를 빼고 싶은 시간대에 더한다
    keepMealTime: bool = False                                 # 식사 시간 확보 (MEAL_PERIODS 중 하나 이상 비우기)
    maxClassesPerDay: int | None = None                        # 하루 최대 수업 수. None 이면 제한 없음
    maxConsecutive: int | None = None                          # 연강 제한 (연속 수업 교시 수). None 이면 제한 없음
    anchor: Anchor | None = None                               # 수업을 모으고 싶은 캠퍼스 쪽. None 이면 어디든
    priorities: list[Priority] = field(default_factory=lambda: list(Priority))   # 중요한 순서
    allocation: AllocationStyle = AllocationStyle.TOP_FIRST

    def avoid_slots(self, periods: int) -> set[TimeSlot]:
        """빼고 싶은 시간대 전체: avoidTimes + 공강 요일의 1..periods 교시 전부."""
        return set(self.avoidTimes) | {TimeSlot(d, p) for d in self.freeDays for p in range(1, periods + 1)}


# ═══════════════════════════ 요청 전체 ═══════════════════════════

@dataclass
class TimetableRequest:
    """시간표 추천 요청 하나."""
    # 학생 정보 (마일리지 배분에 쓴다. bet.dataset.Student 와 같은 뜻)
    grade: int
    budget: int                                                # 총 마일리지
    majorDepartments: list[int] = field(default_factory=list)  # 소속·복수전공 학과. 과목 개설 학과가 여기 있으면 전공자
    retakeCourses: list[int] = field(default_factory=list)     # 재수강 과목 (학정 번호). 나머지는 초수강
    isGraduate: bool | None = None                             # 동점 조건. None 이면 기준 학생 값
    creditCompletionRate: float | None = None
    earnedBefPerAllowed: float | None = None
    constraints: Constraints = field(default_factory=Constraints)
    preferences: Preferences = field(default_factory=Preferences)


# ═══════════════════════════ 가공 ═══════════════════════════

REQUIRED_WEIGHT_MARGIN = 1.0    # 필수 과목·묶음 필수의 중요도 = 듣고 싶은 과목 중 가장 큰 중요도 + 이 값


@dataclass
class ResolvedGroup:
    """후보 분반들 중 서로 다른 과목으로 minCount ~ maxCount 개 (같은 과목의 분반은 하나만 셀 수 있다)."""
    sections: list[tuple[int, int, int]]  # 후보 분반 (학정 번호, 분반, 실습 분반). 블랙리스트는 이미 뺐다
    minCount: int                       # 최소 개수. 필수 과목 1, 묶음 필수 N, 듣고 싶은 과목 0
    maxCount: int                       # 최대 개수. 필수 과목 1, 묶음 필수 후보 과목 수, 듣고 싶은 과목 1
    weight: float                       # 이 묶음에서 고른 과목의 중요도 (마일리지 배분의 Choice.weight)
    label: str                          # 화면·오류 메시지에 보일 이름. 예: "필수 과목 12 (분반 3)", "교양 A"


@dataclass
class ResolvedPreferences:
    """시간표 후보의 점수를 매길 선호 사항 (분반 단위로 가공한 것). 어겨도 후보에서 빼지 않는다."""
    liked: set[tuple[int, int, int]]             # 듣고 싶은 교수이거나 선호하는 과목 종류인 분반
    preferredSlots: set[TimeSlot]           # 듣고 싶은 시간대
    avoidSlots: set[TimeSlot]               # 빼고 싶은 시간대 + 공강 요일 전체
    freeDays: list[int]                     # 공강 요일 (공강 점수용)
    keepMealTime: bool
    maxClassesPerDay: int | None
    maxConsecutive: int | None
    anchorPoint: tuple[float, float] | None     # 앵커 좌표 (건물 좌표와 같은 좌표계). 앵커가 없으면 None
    priorityWeights: dict[Priority, float]  # 우선순위 → 비중. 순위가 높을수록 크고 합은 1 (5개면 5:4:3:2:1)
    allocation: AllocationStyle


@dataclass
class ResolvedRequest:
    """요청을 분반 단위로 가공한 것. 시간표 탐색과 점수 계산은 이것만 본다. 규칙은 파일 맨 위 '시간표 규칙'."""
    required: list[ResolvedGroup]       # 반드시 만족할 묶음 (필수 과목, 묶음 필수)
    optional: list[ResolvedGroup]       # 넣어도 되고 안 넣어도 되는 묶음 (듣고 싶은 과목)
    minCredits: int
    maxCredits: int
    preferences: ResolvedPreferences
    blacklist: set[tuple[int, int, int]]   # 제외 과목·교수·시간대에 걸린 분반. 학점 채우기에서도 뺀다

    def weight_of(self, section: tuple[int, int, int]) -> float:
        """시간표에 넣은 분반의 중요도. 여러 묶음에 들어 있으면 가장 큰 값. 어느 묶음에도 없으면 0."""
        return max((g.weight for g in (*self.required, *self.optional) if section in g.sections), default=0.0)


@dataclass
class StudentFit:
    """분반이 이 학생에게 어떤지. 서비스가 DB 로 계산해 search 에 넘긴다. 키는 Section.key."""
    need: dict[tuple[int, int, int], float] = field(default_factory=dict)  # 필요도 0~1 (need.py). 없으면 0
    major: set[tuple[int, int, int]] = field(default_factory=set)          # 내 전공 분반 (전공·교양 구성)
    # 내 집단(학년·전공 여부)의 지난 커트라인 = 떨어진 사람이 건 가장 큰 마일리지. 0 = 떨어진 사람 없음, 없으면 모름
    cut: dict[tuple[int, int, int], int] = field(default_factory=dict)
    major_share: tuple[float, float] = (0.0, 1.0)   # 내 전공 학점 비율의 범위 (need.major_share). 벗어나면 깎는다


def _matches(ref: CourseRef, section: Section) -> bool:
    return section.course_code == ref.course_code and (ref.division is None or section.division == ref.division)


def _priority_weights(priorities: list[Priority]) -> dict[Priority, float]:
    """중요한 순서 → 비중. n 개면 n : n−1 : … : 1 을 합 1 로 맞춘다."""
    n = len(priorities)
    total = n * (n + 1) / 2
    return {p: (n - i) / total for i, p in enumerate(priorities)}


def resolve(request: TimetableRequest, sections: list[Section],
            anchor_points: dict[Anchor, tuple[float, float]] | None = None) -> ResolvedRequest:
    """요청 + 이번 학기 개설 분반 (+ 앵커 좌표표) → 분반 단위 요청.

    anchor_points: 앵커마다 좌표 (서비스 데이터). 요청의 앵커 좌표가 없으면 앵커를 뺀다 (위치 점수에서 앵커만 빠진다).

    required 묶음 중 고를 수 있는 과목이 minCount 개보다 적게 남은 것이 있으면 ValueError (만족할 수 없는 요청).
    메시지에 묶음 이름이 들어간다. 듣고 싶은 과목의 분반이 모두 제외되면 그 과목은 조용히 뺀다.
    """
    c, pref = request.constraints, request.preferences
    excluded_times = set(c.excluded.times)
    blacklist = {s.key for s in sections
                 if s.course_code in c.excluded.courses
                 or s.professor in c.excluded.professors
                 or excluded_times.intersection(s.times)}

    def allowed(refs: list[CourseRef]) -> list[tuple[int, int, int]]:
        return [s.key for s in sections if s.key not in blacklist and any(_matches(r, s) for r in refs)]

    def n_courses(keys: list[tuple[int, int, int]]) -> int:
        return len({k[0] for k in keys})

    required_weight = max((w.weight for w in pref.wanted), default=1.0) + REQUIRED_WEIGHT_MARGIN

    required = []
    for ref in c.required:
        label = f"필수 과목 {ref.course_code}" + (f" (분반 {ref.division})" if ref.division is not None else "")
        required.append(ResolvedGroup(allowed([ref]), 1, 1, required_weight, label))
    for n, group in enumerate(c.groups, start=1):
        options = allowed(group.candidates)
        required.append(ResolvedGroup(options, group.count, max(n_courses(options), group.count),
                                      required_weight, group.label or f"묶음 필수 {n}번"))
    for group in required:
        available = n_courses(group.sections)
        if available < group.minCount:
            raise ValueError(f"{group.label}: {group.minCount}개가 필요한데 제외 조건을 지나고 개설된 과목이 "
                             f"{available}개뿐이다")

    fixed_courses = {ref.course_code for ref in c.required}      # 이미 필수인 과목은 optional 로 다시 넣지 않는다
    optional = []
    for wanted in pref.wanted:
        options = allowed([wanted.course])
        if wanted.course.course_code in fixed_courses or not options:
            continue
        label = f"듣고 싶은 과목 {wanted.course.course_code}" + (
            f" (분반 {wanted.course.division})" if wanted.course.division is not None else "")
        optional.append(ResolvedGroup(options, 0, 1, wanted.weight, label))

    anchor_point = (anchor_points or {}).get(pref.anchor)

    periods = max((t.period for s in sections for t in s.times), default=0)     # 하루 교시 수 (공강 요일 전체 칸)
    liked = {s.key for s in sections
             if s.key not in blacklist and (s.professor in pref.professors or any(c in pref.classifications for c in s.classifications))}
    preferences = ResolvedPreferences(
        liked=liked, preferredSlots=set(pref.preferredTimes), avoidSlots=pref.avoid_slots(periods),
        freeDays=list(pref.freeDays), keepMealTime=pref.keepMealTime, maxClassesPerDay=pref.maxClassesPerDay,
        maxConsecutive=pref.maxConsecutive, anchorPoint=anchor_point,
        priorityWeights=_priority_weights(pref.priorities),
        allocation=pref.allocation)

    return ResolvedRequest(required, optional, c.minCredits, c.maxCredits, preferences, blacklist)
